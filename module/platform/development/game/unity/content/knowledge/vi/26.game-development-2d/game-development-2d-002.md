# Thiết kế camera orthographic và lựa chọn độ phân giải nội bộ

> **Chương:** Phát triển 2D  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab, lập trình hành vi bằng C# và MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích camera **orthographic** khác camera perspective ở đâu, tính được vùng thế giới nhìn thấy từ `Camera.orthographicSize` và tỉ lệ khung hình.
2. Liên hệ **Pixels Per Unit (PPU)** của Sprite với đơn vị thế giới, kích thước tile/nhân vật và số pixel logic mong muốn trên màn hình.
3. Phân biệt **độ phân giải thiết kế/nội bộ**, **độ phân giải đầu ra** và **độ phân giải tham chiếu UI**; chọn cách render native hoặc pixel-perfect phù hợp phong cách trò chơi.
4. Xử lý màn hình 16:9, 16:10, 4:3 và màn hình rộng bằng chính sách **giữ chiều cao**, **giữ toàn bộ vùng tham chiếu** hoặc **letterbox/crop** có chủ đích.
5. Cấu hình **2D Pixel Perfect Camera** và nhận biết các lựa chọn integer scaling, pixel snapping, Upscale Render Texture theo phiên bản package.
6. Viết component C# điều chỉnh khung nhìn camera khi aspect thay đổi, biết khi nào **không** nên dùng script ấy với Pixel Perfect Camera.
7. Kiểm thử khung hình, độ sắc sprite, UI, camera follow và hiệu năng trên nhiều độ phân giải/bản build đích.

## 1. Vì sao thiết kế camera 2D phải bắt đầu từ thế giới và màn hình?

Một nhân vật 2D có sprite 32×32 px có thể trông rất sắc trên màn 960×540 nhưng nhòe ở màn 1280×800 nếu bị scale phân số. Một map platformer được thiết kế đủ không gian hai bên ở 16:9 có thể cắt mất lối đi trên màn 4:3. Trong khi đó, tăng texture resolution hoặc giảm `Camera.orthographicSize` không giải quyết được cả ba vấn đề.

Để thiết kế nhất quán, cần xác định ba lớp:

```mermaid
flowchart LR
    A[Sprite / Tilemap: pixel nguồn và PPU] --> B[World units: tọa độ 2D]
    B --> C[Orthographic Camera: vùng nhìn thấy]
    C --> D[Render resolution: pixel được render]
    D --> E[Display resolution: màn hình / cửa sổ]
    F[Canvas Scaler + anchors: UI] --> E
```

| Lớp | Ý nghĩa | Ví dụ dùng xuyên suốt |
| --- | --- | --- |
| **Pixel nguồn** | Pixel có trong texture/sprite, không phải luôn là pixel cuối trên màn. | Tile 16×16, nhân vật 32×32 px. |
| **PPU (Pixels Per Unit)** | Bao nhiêu pixel của sprite tương ứng 1 đơn vị world khi scale là 1. | **16 PPU**. |
| **World units** | Không gian đặt SpriteRenderer, Tilemap, Collider2D và Camera. | Một tile 16 px rộng **1 world unit**. |
| **Orthographic Size** | **Nửa chiều cao** vùng world nhìn thấy, không phải độ rộng hoặc số pixel. | `5.625` world units. |
| **Reference/internal resolution** | Mục tiêu pixel logic để bố trí game hoặc render pixel art. | **320×180**. |
| **Output/display resolution** | Kích thước khung hình người chơi thực sự xem. | **960×540**, **1280×720** hoặc **1280×800**. |
| **UI reference resolution** | Hệ tọa độ tham chiếu cho bố cục Canvas Scaler. | Có thể là **1920×1080**; không bắt buộc bằng 320×180. |

**Không nhầm:** Camera thấy bao nhiêu **world units** là bài toán khung hình. GPU render ở bao nhiêu **pixel** là bài toán render resolution. UI nằm ở đâu trên màn là bài toán layout. Những hệ này liên quan nhưng không thay thế nhau.

## 2. Camera orthographic hoạt động thế nào?

Ở chế độ **Perspective**, đối tượng ở xa thường nhỏ hơn do phép chiếu phối cảnh; góc nhìn (FOV) là tham số quan trọng. Ở chế độ **Orthographic**, các đường chiếu song song: vật thể không tự nhỏ đi chỉ vì nằm xa camera theo chiều sâu.

Trong Unity, chọn Camera và bật **Projection = Orthographic**. Khi ấy:

\[
H_\text{world}=2S
\qquad
W_\text{world}=2S\,a
\]

Trong đó:

- \(S\) là `Camera.orthographicSize` (nửa chiều cao tính bằng world units).
- \(a=W_\text{pixel}/H_\text{pixel}\) là **aspect ratio** của vùng camera render, với giả định viewport toàn màn.
- \(H_\text{world}\), \(W_\text{world}\) là chiều cao/rộng **vùng world** nhìn thấy.

Ví dụ, với `orthographicSize = 5.625` và màn **16:9**:

- Chiều cao world: `2 × 5.625 = 11.25` units.
- Chiều rộng world: `11.25 × (16/9) = 20` units.
- Nếu sprite tile 16 px có **PPU = 16**, mỗi tile rộng **1 unit**, camera thấy khoảng **20 tile ngang × 11.25 tile dọc**.

Với cùng size ấy trên màn **4:3**, chiều cao vẫn 11.25 nhưng chiều rộng giảm xuống `11.25 × 4/3 = 15` units. Màn rộng hơn **20:9** thấy `11.25 × 20/9 = 25` units ngang. Chính sách giữ chiều cao này có thể làm mất các vùng gameplay quan trọng trên màn hẹp.

**Độ sâu vẫn tồn tại:** Camera orthographic vẫn có near/far clipping planes. SpriteRenderer còn chịu Sorting Layer, Order in Layer, khoảng cách và các cơ chế sắp xếp theo cấu hình renderer; bật Orthographic không biến Z thành vô nghĩa.

### Một phép tính thường gặp với Sprite

Trong Sprite Importer:

\[
\text{Kích thước world (units)}
=\frac{\text{kích thước pixel sprite}}{\text{PPU}}\times\text{Transform scale}
\]

Khi `Transform.localScale = (1, 1, 1)`:

| Sprite | PPU | Kích thước world |
| --- | ---: | --- |
| Tile 16×16 px | 16 | **1×1 units** |
| Nhân vật 32×32 px | 16 | **2×2 units** |
| Icon bản đồ 64×32 px | 16 | **4×2 units** |
| Tile 16×16 px | 32 | **0.5×0.5 units** |

**PPU không phải nút tăng chất lượng texture.** Đổi PPU sẽ thay kích thước sprite trong thế giới, có thể làm lệch Tilemap Grid, Collider2D, animation và vị trí nền. Nên thống nhất PPU sớm cho một bộ sprite cùng phong cách; sprite kích thước khác vẫn có thể dùng PPU chung.

## 3. Chọn khung nhìn tham chiếu trước khi chọn độ phân giải xuất

Ví dụ game **pixel-art platformer** chọn:

| Quyết định | Giá trị tham chiếu |
| --- | --- |
| Kích thước nội bộ/thiết kế | **320×180 pixel** (16:9). |
| PPU sprite/tilemap | **16**. |
| Pixel logic theo chiều cao | **180 px**. |
| Chiều cao world | `180 / 16 =` **11.25 units**. |
| `orthographicSize` | `11.25 / 2 =` **5.625**. |
| Chiều rộng world ở 16:9 | `320 / 16 =` **20 units**. |
| Độ phân giải output tham khảo | **960×540** (3×), **1280×720** (4×). |

Công thức gắn **reference height – PPU – camera**:

\[
S=\frac{H_\text{reference pixel}}{2\,\text{PPU}}
\]

Với `H_reference = 180`, `PPU = 16`, ta nhận `S = 5.625`. Nếu camera render nội dung ở đúng **320×180** rồi phóng nguyên số lên **960×540**, mỗi pixel logic trở thành **3×3 pixel đầu ra**, giữ nét vuông cho pixel art khi dùng lọc Point/Nearest và pipeline phù hợp.

**Đừng suy ngược rằng chỉ đặt `orthographicSize = 5.625` sẽ tự tạo ảnh 320×180.** Nếu Camera render trực tiếp lên màn 1920×1080, GPU có thể render ở độ phân giải màn hình (hoặc theo render scale của pipeline), còn `orthographicSize` chỉ điều khiển khung world. Muốn có **độ phân giải render nội bộ xác định**, cần workflow phù hợp như **2D Pixel Perfect Camera** hoặc **RenderTexture**.

### Khi nào không nên cố định 320×180?

- **Game vector/HD 2D:** sprite/animation độ phân giải cao, chữ nhỏ, nhiều hiệu ứng hậu xử lý; render ở native resolution hoặc resolution scale hợp lý có thể đẹp hơn.
- **Pixel art cạnh sắc:** độ phân giải logic thấp và **integer upscale** có thể giữ phong cách nhất quán.
- **Mobile đa tỉ lệ:** cần chọn thêm chính sách lộ vùng world, crop hoặc viền đen, không chỉ nhân đôi pixel.
- **Game nhiều UI văn bản:** UI có thể cần render ở độ phân giải đầu ra để font sắc, dù world pixel art được render ở 320×180.

## 4. Ba chính sách xử lý thay đổi aspect ratio

Giả sử camera đã được cân chỉnh để thấy **20×11.25 world units** ở màn tham chiếu 16:9.

| Chiến lược | Cách thực hiện | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Giữ chiều cao** | Giữ `orthographicSize = 5.625` dù màn đổi aspect. | Nhân vật có cùng kích thước dọc, màn rộng thấy thêm phía ngang. | Màn hẹp **cắt bớt nội dung hai bên**. |
| **Giữ đầy đủ vùng tham chiếu** | Khi màn hẹp, tăng orthographic size đủ để giữ toàn bộ chiều rộng 20 units; khi màn rộng, giữ chiều cao cũ. | Không mất nội dung trọng yếu của khung tham chiếu. | Màn hẹp thấy thêm chiều dọc, nhân vật nhỏ hơn trong khung. |
| **Letterbox/pillarbox** | Giữ tỉ lệ 16:9 bằng viewport hoặc ảnh render, thêm viền ở phần màn dư. | Bố cục gameplay ổn định ở mọi màn. | Không dùng hết diện tích màn hình; vị trí UI phải tính vùng hiển thị. |

Một lựa chọn khác là **crop để phủ kín màn**: giữ kín màn không có viền, nhưng có thể cắt mất mép trái/phải hoặc trên/dưới. Với game platformer, HUD, kẻ địch ngoài mép và camera bounds phải được thiết kế theo **vùng thực sự nhìn thấy**, không mặc định ai cũng thấy trọn 16:9.

### Giữ toàn bộ vùng tham chiếu (không crop)

Với tỉ lệ tham chiếu \(a_r=16/9\) và tỉ lệ màn hiện tại \(a_c\), camera có thể tính:

\[
S_\text{fit}=S_\text{base}\,\max\!\left(1,\frac{a_r}{a_c}\right)
\]

- Màn **16:9**: `S_fit = 5.625`, thấy **20×11.25 units**.
- Màn **4:3**: `S_fit = 5.625 × (16/9)/(4/3) = 7.5`, thấy **20×15 units**.
- Màn **20:9**: `S_fit = 5.625`, thấy **25×11.25 units**.
- Màn **16:10**: `S_fit = 6.25`, thấy **20×12.5 units**.

Đây là chiến lược **mở rộng vùng nhìn thấy** để luôn giữ vùng 20×11.25 world, **không phải giữ tỷ lệ pixel-perfect**. Người chơi trên màn hẹp có thể thấy nhiều trục dọc hơn nên camera bounds, spawn vùng ngoài màn và vị trí UI cần được kiểm tra.

## 5. Độ phân giải nội bộ và integer upscale

**Độ phân giải nội bộ** trong game 2D có hai cách sử dụng thường gặp:

1. **Độ phân giải thiết kế:** nhóm vẽ icon, tile, nhân vật, bố trí camera cho vùng pixel logic như 320×180. Camera vẫn có thể render trực tiếp ở độ phân giải màn, nên **chưa chắc có một render target 320×180 thực**.
2. **Độ phân giải render nội bộ thật:** thế giới 2D được render vào một render target thấp rồi **phóng to** để đưa lên màn, có thể dùng **Pixel Perfect Camera** hoặc một **RenderTexture** do dự án quản lý.

Không nên gọi cả hai là "Screen Resolution". `Screen.SetResolution` chủ yếu yêu cầu thay đổi kích thước cửa sổ/độ phân giải đầu ra theo nền tảng, **không tự tạo pipeline render 320×180 rồi phóng nguyên số**.

### Integer scaling

Với nguồn 320×180 px, nếu cần **không làm méo mỗi pixel nguồn**, hệ số upscale nguyên có thể tính:

\[
k=\left\lfloor \min\!\left(\frac{W_\text{output}}{320},
\frac{H_\text{output}}{180}\right)\right\rfloor
\]

Chọn \(k\geq 1\) khi màn đủ lớn. Vùng ảnh hiển thị có kích thước \(320k\times180k\); phần màn dư có thể là viền đen hoặc màu nền.

| Đầu ra | Hệ số nguyên lớn nhất vừa màn | Kích thước ảnh | Khoảng dư nếu căn giữa |
| --- | ---: | --- | --- |
| **960×540** | **3×** | 960×540 | Không dư. |
| **1280×720** | **4×** | 1280×720 | Không dư. |
| **1280×800** | **4×** | 1280×720 | **40 px trên + 40 px dưới**. |
| **1024×768** | **3×** | 960×540 | **32 px trái/phải**, **114 px trên/dưới**. |

Trường hợp 1024×768 có khoảng trống trên cả hai trục vì **hệ số phải nguyên**; nếu muốn phủ nhiều màn hơn thì chấp nhận **scale phân số**, crop, hoặc thay reference/resolution policy. Màn nhỏ hơn ảnh tham chiếu có thể cho \(k=0\), khi ấy phải giảm reference, downscale theo chính sách khác hoặc dùng lối render khác — **không** thể integer-upscale với hệ số dương để vừa màn.

**Quan trọng:** bảng chỉ minh họa **mô hình upscale 320×180 giữ nguyên tỉ lệ**. Pixel Perfect Camera có thể cho những lựa chọn crop/stretch/viewport và render texture khác; kích thước thực của render target cần kiểm tra trong bản Unity/package đang sử dụng, không khẳng định mọi thiết lập của package đều đúng như bảng.

### RenderTexture hoặc render scale có phải Pixel Perfect Camera?

Nếu game cần luồng tùy chỉnh, có thể đặt Camera world render vào một **RenderTexture** cỡ 320×180, rồi hiển thị lên RawImage/quad bằng **Point/Nearest sampling**, giữ tỉ lệ và integer upscale trong một vùng trình bày. Với cách này bạn phải tự xử lý các vấn đề: khung nhìn, viewport, letterbox, resize/đổi màn hình, input mapping, UI overlay, lifecycle của RenderTexture và memory.

**URP Render Scale** hay dynamic resolution giảm/tăng số pixel render để cân bằng GPU, nhưng không có nghĩa tự động giữ pixel art sắc theo **bội số nguyên** hoặc theo PPU của Sprite. Khi dùng chúng với Pixel Perfect Camera, phải kiểm tra tương tác tính năng và pipeline theo phiên bản, không bật chồng nhiều cơ chế điều chỉnh độ phân giải một cách ngẫu nhiên.

## 6. Pixel Perfect Camera cho game pixel art

Unity có công cụ **2D Pixel Perfect Camera** thuộc hệ 2D Pixel Perfect (tùy phiên bản có package `com.unity.2d.pixel-perfect`). Cách đặt menu, nhóm thiết lập và tương thích với URP 2D Renderer/Cinemachine có thể thay đổi theo phiên bản Unity; kiểm tra **Package Manager** và Inspector hiện tại.

Trong scene có Camera 2D:

1. Kiểm tra camera ở **Projection = Orthographic**, hướng nhìn vuông góc mặt phẳng chơi XY (thường Camera ở Z âm nhìn về phía Z dương).
2. Gắn **Pixel Perfect Camera** trên camera đang vẽ world sprite.
3. Đặt **Assets Pixels Per Unit = 16**, phải thống nhất với PPU của các sprite/tile đang dùng.
4. Đặt **Reference Resolution = 320×180** (hai trường X/Y), trùng khung thiết kế.
5. Bắt đầu với **Point (no filter)** cho sprite pixel art và texture import phù hợp; kiểm tra sprite sheet/atlas không bị nhòe viền do padding.
6. Xem các thiết lập **Upscale Render Texture**, **Pixel Snapping**, **Crop Frame X/Y** và lựa chọn stretch/fill tương ứng, nếu phiên bản package cung cấp. Chọn chính sách theo việc game cần **giữ nguyên pixel**, **hiện thêm thế giới** hay **cắt/viền**.
7. Chạy ở 960×540, 1280×720, 1280×800 và 1024×768; quan sát ranh giới pixel bằng Game View và player build.

**Ý nghĩa cần hiểu, thay vì học thuộc tên toggle:**

| Khái niệm | Muốn đạt điều gì? | Phải kiểm tra |
| --- | --- | --- |
| **Assets PPU** | 1 world unit ứng với số pixel nguồn nhất quán. | Sprite Importer, Tilemap Cell Size, scale prefab. |
| **Reference Resolution** | Số pixel logic dùng làm cơ sở bố cục khung world. | Tỉ lệ so với màn thật, số tile nhìn thấy. |
| **Upscale Render Texture** | Dùng bề mặt render nội bộ phù hợp trước khi đưa lên màn khi tính năng được bật/hỗ trợ. | Độ sắc pixel, fill/crop, kích thước target thực tế. |
| **Pixel Snapping** | Căn vị trí render sprite về lưới pixel theo quy tắc pipeline. | Chuyển động có giật nhỏ hay không; SpriteRenderer/animation tương thích. |
| **Crop Frame / Stretch Fill** | Quyết định phần nội dung bị cắt, viền màn và khả năng kéo giãn. | UI/hitbox có bị cắt, hình có bị méo hoặc scale phân số không. |

**Tránh xung đột:** Pixel Perfect Camera có thể tự điều chỉnh camera size/framing hoặc viewport. **Không đồng thời** gắn script tự sửa `Camera.orthographicSize` ở mục 7 vào **cùng camera** rồi mong hai hệ luôn nhất quán. Chọn một chủ sở hữu framing; nếu có Cinemachine, dùng cơ chế tích hợp Pixel Perfect tương ứng phiên bản thay vì để virtual camera và script chỉnh lens tranh quyền.

### Pixel snapping và camera follow

Với **PPU = 16**, một pixel nguồn tương ứng `1/16 = 0.0625` world unit. Phép snap tọa độ world trong một demo đơn giản có dạng:

```csharp
float step = 1f / 16f;
float x = Mathf.Round(worldX / step) * step;
float y = Mathf.Round(worldY / step) * step;
```

Đây chỉ là **phép tính lưới world**, không phải toàn bộ thuật toán Pixel Perfect Camera. Smooth follow theo chuyển động subpixel, Rigidbody2D interpolation, camera shake và animation có thể làm pixel dịch không đều khi render. Hãy chọn một chiến lược có chủ đích: ưu tiên lưới pixel sắc và chuyển động theo bước pixel, hoặc chấp nhận subpixel/sampling mượt hơn khi art direction yêu cầu.

## 7. Mã C#: khung Orthographic không cắt vùng tham chiếu

Nếu game dùng **camera orthographic thông thường**, không gắn Pixel Perfect Camera trên cùng camera, bạn có thể tính `orthographicSize` từ reference resolution, PPU và aspect. Tách phép toán khỏi MonoBehaviour để unit test dễ dàng.

Tạo **`OrthoFramingMath.cs`**:

```csharp
using System;
using UnityEngine;

public static class OrthoFramingMath
{
    // Giữ cả vùng world tham chiếu; mở rộng vùng nhìn nếu cần.
    public static float CalculateHalfHeight(
        int referenceWidth, int referenceHeight,
        int pixelsPerUnit, float viewportAspect,
        bool preserveWholeReferenceArea)
    {
        if (referenceWidth <= 0)
            throw new ArgumentOutOfRangeException(nameof(referenceWidth));
        if (referenceHeight <= 0)
            throw new ArgumentOutOfRangeException(nameof(referenceHeight));
        if (pixelsPerUnit <= 0)
            throw new ArgumentOutOfRangeException(nameof(pixelsPerUnit));
        if (viewportAspect <= 0f ||
            float.IsNaN(viewportAspect) ||
            float.IsInfinity(viewportAspect))
            throw new ArgumentOutOfRangeException(nameof(viewportAspect));

        float baseSize = referenceHeight / (2f * pixelsPerUnit);
        if (!preserveWholeReferenceArea)
            return baseSize; // Chính sách giữ chiều cao.

        float referenceAspect = referenceWidth / (float)referenceHeight;
        return baseSize * Mathf.Max(1f, referenceAspect / viewportAspect);
    }
}
```

Tạo **`OrthoReferenceFramer.cs`**, gắn vào Camera muốn tự cập nhật khi cửa sổ/màn hình thay đổi:

```csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class OrthoReferenceFramer : MonoBehaviour
{
    [Header("Reference world and sprite scale")]
    [SerializeField, Min(1)] private int referenceWidth = 320;
    [SerializeField, Min(1)] private int referenceHeight = 180;
    [SerializeField, Min(1)] private int pixelsPerUnit = 16;
    [SerializeField] private bool preserveWholeReferenceArea = true;

    private Camera targetCamera;
    private int lastWidth = -1;
    private int lastHeight = -1;

    private void OnEnable()
    {
        targetCamera = GetComponent<Camera>();
        targetCamera.orthographic = true;
        ApplyFrame(true);
    }

    private void LateUpdate()
    {
        // Tránh ghi lại orthographicSize khi độ phân giải không đổi.
        ApplyFrame(false);
    }

    private void OnValidate()
    {
        referenceWidth = Mathf.Max(1, referenceWidth);
        referenceHeight = Mathf.Max(1, referenceHeight);
        pixelsPerUnit = Mathf.Max(1, pixelsPerUnit);
    }

    private void ApplyFrame(bool force)
    {
        // Ví dụ giả định camera full-screen, không targetTexture
        // và không dùng chia đôi viewport/split-screen.
        int width = Screen.width;
        int height = Screen.height;
        if (width <= 0 || height <= 0) return;
        if (!force && width == lastWidth && height == lastHeight)
            return;

        float aspect = width / (float)height;
        targetCamera.orthographicSize =
            OrthoFramingMath.CalculateHalfHeight(
                referenceWidth, referenceHeight,
                pixelsPerUnit, aspect,
                preserveWholeReferenceArea);

        lastWidth = width;
        lastHeight = height;
    }
}
```

**Cách thử:**

- Gắn `OrthoReferenceFramer` vào một Camera mới **không có Pixel Perfect Camera**. Thiết lập reference `320×180`, PPU `16`.
- Bật `preserveWholeReferenceArea` rồi đổi Game View giữa 16:9, 4:3, 20:9; so `orthographicSize` với bảng ở mục 4.
- Tắt tùy chọn đó: size luôn bằng **5.625**, trên 4:3 chỉ nhìn được **15 units ngang**.
- Tạo vùng mốc `FrameBounds` 20×11.25 world units để quan sát không bị crop với chính sách giữ vùng tham chiếu.

Script trên lấy aspect từ `Screen.width/height`, chỉ phù hợp camera **toàn màn**. Với split-screen, camera render vào `RenderTexture` hoặc camera viewport dạng letterbox, tính aspect từ **đúng viewport/target đang vẽ** thay vì dùng kích thước cả màn. Nếu game dùng Cinemachine và nó điều khiển lens, cần đặt chính sách framing ở **một nơi duy nhất**.

## 8. Chuyển động camera, Tilemap và pixel grid

Một game platformer thường có camera đi theo nhân vật; chiến lược follow có thể làm thay đổi cảm giác chơi dù orthographic size đã chính xác.

| Lớp chuyển động | Nhiệm vụ | Nguy cơ |
| --- | --- | --- |
| **Rigidbody2D/Player motor** | Di chuyển nhân vật trong thế giới XY, giải quyết va chạm. | Đọc sai thời điểm physics gây jitter. |
| **Camera follow** | Chọn mục tiêu, độ trễ, dead zone và giới hạn camera. | Camera chuyển subpixel khiến pixel art rung/răng cưa. |
| **Pixel snapping / Pixel Perfect Camera** | Căn hiển thị vào lưới pixel theo thiết lập. | Snap quá mạnh khiến camera nhảy từng bước nhìn rõ. |
| **Camera bounds** | Ngăn camera thấy ngoài bản đồ. | Bounds tính ở một aspect rồi áp cho tất cả màn, lộ vùng trống. |
| **Tilemap/Grid** | Đặt tile thẳng hàng theo cell/world units. | PPU, cell size, scale hoặc texture filter không đồng nhất. |

**Một ví dụ bounds:** map rộng **32 units**, camera tham chiếu nhìn thấy **20 units ngang**, nên tâm camera có thể được giới hạn từ `x = 10` đến `x = 22` nếu map trải `x = 0..32`. Nhưng màn 20:9 với chính sách giữ chiều cao thấy **25 units**: khi ấy nửa chiều rộng là 12.5, nên giới hạn phù hợp thành `x = 12.5..19.5`. Nếu không tính lại bounds, camera có thể lộ ra ngoài map.

Nguyên tắc 2D:

1. Dùng `FixedUpdate`/physics để áp vận tốc hoặc lực theo yêu cầu controller; khi đọc vị trí nhân vật cho camera, cân nhắc **Rigidbody2D Interpolation** nếu movement theo nhịp FixedUpdate.
2. Cập nhật camera follow ở `LateUpdate` hoặc thông qua hệ camera của dự án để lấy vị trí sau khi gameplay cập nhật.
3. Với pixel art, kiểm tra cách **Pixel Perfect Camera và camera follow** làm tròn vị trí. Đừng tự thêm một phép snap thứ hai vào mọi đối tượng nếu package đã giải quyết hiển thị.
4. Với camera shake hoặc parallax, thử tại output **không chia hết** tỉ lệ tham chiếu và trên thiết bị thật; hiệu ứng subpixel có thể được chấp nhận nếu art direction chủ đích.
5. Không scale toàn bộ Tilemap lên/xuống để “vừa màn” khi thực chất cần đổi camera framing; scale ảnh hưởng Collider2D, tọa độ world và bố cục gameplay.

### Nền parallax và camera orthographic

Orthographic projection **không có hiệu ứng thu nhỏ theo chiều sâu tự động**. Nền parallax có thể sử dụng script thay vị trí các lớp nền theo một **tỉ lệ dịch chuyển** so với camera, ví dụ lớp xa dịch 0.2 lần còn lớp gần dịch 0.8 lần. Những tỉ lệ đó là **quy tắc hình ảnh**, không tự phát sinh chỉ vì tăng/giảm Z. Hãy bảo đảm các nền phủ đủ khung hình sau khi camera mở rộng ở màn rất rộng.

## 9. UI không dùng chung quy ước pixel với thế giới một cách máy móc

Trong uGUI, **Canvas Scaler** điều chỉnh bố cục UI theo không gian của Canvas. Ví dụ `Scale With Screen Size`, `Reference Resolution = 1920×1080`, `Screen Match Mode = Match Width Or Height` cho HUD giúp icon, thanh máu và nút có kích thước tương quan với màn.

| Vấn đề | Camera/World | Canvas/UI |
| --- | --- | --- |
| Kích thước nhân vật | `PPU`, Transform scale và `orthographicSize`. | Không do Canvas Scaler quyết định. |
| Kích thước nút Pause | Không quyết định trực tiếp. | `RectTransform`, anchors, Canvas Scaler. |
| Khu vực an toàn điện thoại | Camera có thể cần framing để gameplay không bị che. | Dùng **Screen.safeArea** và anchors cho HUD quan trọng. |
| Chữ và icon sắc | Pixel Perfect Camera hoặc native rendering theo art style. | Có thể render UI ở độ phân giải đầu ra để text sắc. |
| Vùng ngoài 16:9 | Framing, crop hoặc letterbox. | UI cần chọn nằm **trong vùng game** hay nằm trên toàn màn. |

Ví dụ một game world render ở **320×180** rồi phóng lên **1280×720**, nhưng HUD dùng Canvas tham chiếu **1920×1080**. Hai độ phân giải tham chiếu khác nhau vẫn hợp lý vì **pixel của thế giới** và **pixel bố cục UI** có mục tiêu khác nhau.

Nếu cả UI cũng là pixel art, bạn có thể đưa UI vào cùng pipeline low-resolution theo thiết kế; nhưng chữ nhỏ có thể khó đọc ở màn nhỏ. Cần kiểm tra các nút bấm, vùng chạm, accessibility và độ nét. Đừng thay Canvas Scaler thành `320×180` chỉ để “khớp camera” mà không xét kích thước tương tác thực tế.

### Letterbox và thao tác chuột/chạm

Khi world được vẽ vào một **vùng con** của màn hình:

- UI **Screen Space - Overlay** vẫn có thể phủ **toàn bộ** màn, kể cả vùng viền.
- Tọa độ màn dùng cho raycast/chuyển sang world phải được diễn giải theo **camera viewport/RenderTexture** phù hợp. Nếu có viewport con hoặc RawImage hiển thị render target, click trong viền đen không tương đương click trong game.
- `Camera.ScreenToWorldPoint` dùng camera/cấu hình viewport thực tế, và chiều Z đầu vào cần có nghĩa khi đổi screen → world; không dùng bừa `Vector3.zero` rồi mong tọa độ 2D đúng ở mọi camera.
- Trên điện thoại có notch, rounded corners, thanh điều hướng, kiểm tra **safe area**, đặc biệt các nút Pause, Inventory, Attack.

## 10. Hiệu năng: giảm pixel render có tác dụng gì?

Chi phí GPU không chỉ phụ thuộc số GameObject. Full-screen effects, shader/lighting 2D, overdraw và kích thước render target ảnh hưởng mạnh tới số fragment cần xử lý. Độ phân giải render thấp hơn có thể giảm **số pixel xử lý**, nhưng không tự giảm chi phí CPU/Physics2D/AI.

Ví dụ một **render target RGBA32 không nén, không mipmaps**, chỉ tính lớp màu cơ bản:

| Render target | Số pixel | Dung lượng màu một buffer |
| --- | ---: | ---: |
| **320×180** | 57.600 | **230.400 byte = 225 KiB** |
| **960×540** | 518.400 | **2.073.600 byte ≈ 1.98 MiB** |
| **1920×1080** | 2.073.600 | **8.294.400 byte ≈ 7.91 MiB** |

Về **số pixel**, 1920×1080 nhiều hơn 320×180 **36 lần**. Đây **không có nghĩa FPS tăng đúng 36 lần** khi render thấp: còn các color/depth buffer, hậu xử lý, fill-rate, texture sampling, pipeline 2D Renderer, UI output, CPU và chi phí upscale.

**Nếu RenderTexture có depth buffer, MSAA hoặc nhiều attachment**, memory tăng so với bảng; nếu runtime giữ một RT nội bộ và thêm framebuffer đầu ra thì **cả hai** có thể cùng tồn tại. Cần đo Memory Profiler và GPU time trong bản build.

### Các lựa chọn tối ưu cần kiểm chứng

- Với pixel art, dùng texture import **Point**, nén/atlas và padding thích hợp; texture compression mạnh có thể làm méo màu/viền pixel.
- Với camera orthographic, không tạo thêm nhiều camera/RenderTexture full-screen nếu không cần; mỗi camera pass có chi phí riêng.
- **Sprite Atlas** và batching có thể giảm texture switch, nhưng UI masking, material, Sorting Layer, shader/2D lighting còn ảnh hưởng draw call.
- Với URP 2D Renderer, kiểm tra **2D Lights**, shadow và post-processing; màn hình render thấp có thể giảm fragment cost nhưng shader/đèn vẫn có ngân sách.
- So sánh **Profiler CPU/GPU**, **Frame Debugger**, memory và cảm nhận hình ảnh trên đúng thiết bị đích; Game View của Editor chưa đủ chứng minh chất lượng phát hành.

## 11. Kiểm thử công thức framing bằng NUnit

Vì `OrthoFramingMath` chỉ nhận số và trả về một kích thước, có thể kiểm tra bằng **Unity Test Framework — Edit Mode**, không cần tạo Camera hoặc scene. Đặt test vào test assembly có tham chiếu mã gameplay, tạo file **`OrthoFramingMathTests.cs`**:

```csharp
using System;
using NUnit.Framework;
using UnityEngine;

public sealed class OrthoFramingMathTests
{
    [TestCase(16f / 9f, 5.625f)]
    [TestCase(4f / 3f, 7.5f)]
    [TestCase(20f / 9f, 5.625f)]
    [TestCase(16f / 10f, 6.25f)]
    public void FitWholeReference_UsesExpectedSize(
        float aspect, float expected)
    {
        float size = OrthoFramingMath.CalculateHalfHeight(
            320, 180, 16, aspect, true);

        Assert.That(size, Is.EqualTo(expected).Within(0.0001f));
    }

    [Test]
    public void FourThree_FitPreservesTwentyUnitsWidth()
    {
        float aspect = 4f / 3f;
        float size = OrthoFramingMath.CalculateHalfHeight(
            320, 180, 16, aspect, true);
        float visibleWidth = 2f * size * aspect;

        Assert.That(
            visibleWidth, Is.EqualTo(20f).Within(0.0001f));
    }

    [Test]
    public void KeepHeightOnFourThree_CropsHorizontalArea()
    {
        float aspect = 4f / 3f;
        float size = OrthoFramingMath.CalculateHalfHeight(
            320, 180, 16, aspect, false);

        Assert.That(size, Is.EqualTo(5.625f).Within(0.0001f));
        Assert.That(
            2f * size * aspect,
            Is.EqualTo(15f).Within(0.0001f));
    }

    [Test]
    public void InvalidPpuIsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            OrthoFramingMath.CalculateHalfHeight(
                320, 180, 0, 16f / 9f, true));
    }
}
```

**Giới hạn:** test trên xác minh công thức và các điều kiện biên. Nó **không chứng minh** Pixel Perfect Camera đang pack/scale đúng, sprite không nhòe, safe area không che UI, hay camera đang đọc đúng aspect của RenderTexture. Những vấn đề đó phải được kiểm tra **bằng scene và player build**.

## 12. Bài thực hành: camera platformer 320×180 trên nhiều màn hình

**Tình huống:** làm game platformer 2D có Tilemap và nhân vật sprite pixel art. Thiết kế world tham chiếu rộng **20 tile**, cao **11.25 tile** (mỗi tile rộng 1 unit) và phải quyết định cách hiển thị khi người chơi dùng màn hình không phải 16:9.

### Dữ kiện

| Thành phần | Giá trị |
| --- | --- |
| Sprite tile | **16×16 px**, PPU **16**, world scale **1**. |
| Sprite nhân vật | **32×32 px**, cùng PPU 16. |
| Độ phân giải thiết kế | **320×180**, tỉ lệ **16:9**. |
| Camera tham chiếu | Orthographic, size **5.625**. |
| Màn A | **960×540**. |
| Màn B | **1280×800**. |
| Màn C | **1024×768**. |
| Màn D | **20:9** (chỉ so world framing). |

**Giả định khi tính số:** camera render toàn màn, không có viewport tùy chỉnh; world là mặt phẳng XY, sprite scale = 1, không có hiệu ứng zoom khác. Các tình huống được tính **độc lập**, không cộng dồn thay đổi size hoặc scale giữa các lần thử.

### Phần A — Thiết lập camera và tile

1. Tạo project/scene Unity 2D, đặt `Tilemap` hoặc một dãy SpriteRenderer 16×16 px để đánh dấu chiều rộng 20 units. Cho sprite **PPU = 16** trong Importer; kiểm tra `Transform.localScale = 1` và tile/collider đúng kích thước.
2. Tạo nhân vật 32×32 px. Theo công thức, nhân vật chiếm **2×2 units**; không thay scale để cố làm nó vừa màn trước khi tính framing.
3. Chọn Camera, bật **Orthographic**, size **5.625**. Tạo mốc ở world `x = -10` và `x = +10`, `y = -5.625` và `y = +5.625` quanh tâm `(0, 0)` để quan sát vùng tham chiếu.
4. Thử Game View 16:9, 4:3 và 20:9 trong chế độ **giữ chiều cao**. Ghi nhận vùng world ngang và mốc bị mất trên màn hẹp.
5. Gắn `OrthoReferenceFramer`, bật `preserveWholeReferenceArea`; thử lại. Ở 4:3, size phải tăng lên **7.5**, bảo toàn 20 units ngang và nhìn thêm vùng dọc.

### Phần B — Pixel-perfect và độ phân giải nội bộ

1. **Tạo một lượt thử hoặc Camera riêng** không gắn `OrthoReferenceFramer`; thêm **Pixel Perfect Camera** theo package/phiên bản đang dùng.
2. Cấu hình **Assets PPU = 16**, **Reference Resolution = 320×180**, sprite import **Point**, giữ art scale nhất quán.
3. Tìm thiết lập liên quan **Upscale Render Texture / Pixel Snapping / Crop Frame** trên Inspector, chọn cách giữ pixel sắc và vùng màn theo yêu cầu.
4. Với giả định **render nguồn 320×180 và integer scale để nằm gọn trong màn**, tính hệ số cho 960×540, 1280×800 và 1024×768.
5. Quan sát **kết quả thật** của Pixel Perfect Camera: số pixel, vùng viền/crop, transform sprite khi nhân vật di chuyển nửa pixel world. Nếu không giống bảng, ghi lại package version và chính sách crop/stretch/RT đã chọn; không ép lý thuyết integer scaling thành lời khẳng định về mọi mode.
6. Thêm `Canvas` có `Canvas Scaler` tham chiếu 1920×1080, một thanh máu và nút Pause. Chạy lại ba màn để xác nhận HUD không bị cắt và nút có kích thước phù hợp.
7. Thử camera follow trong khi Player di chuyển với Rigidbody2D. So cảm giác chuyển động giữa snap và không snap; ghi nhận pixel crawl/jitter nếu có.

### Phần C — Hiệu năng và đối chiếu

1. Thử render ở độ phân giải màn cao, rồi thử pipeline world low-resolution/Pixel Perfect có cấu hình phù hợp; ghi Frame Debugger, GPU/CPU frame time, texture/RenderTexture memory và độ sắc.
2. Nếu dùng URP 2D Renderer, bật/tắt một vài 2D Light hoặc post-processing để xem chi phí có phụ thuộc số pixel render hay không.
3. Thử một màn có notch/safe area bằng Device Simulator hoặc thiết bị tương ứng; kiểm tra HUD quan trọng không nằm ngoài vùng an toàn.
4. Xác nhận camera bounds theo **chiều rộng world thực tế** sau khi thay aspect; các vùng gameplay chính không được nằm ngoài camera chỉ vì test trước đó ở 16:9.

### Tự đối chiếu

| Câu hỏi/điều kiện độc lập | Kết quả kỳ vọng |
| --- | --- |
| Tile 16 px, PPU 16, scale 1 | **1×1 world units**. |
| Nhân vật 32 px, PPU 16, scale 1 | **2×2 world units**. |
| Reference height 180 px, PPU 16 | **Orthographic Size = 5.625**. |
| Size 5.625 ở 16:9 | **20×11.25 world units**. |
| Size 5.625 ở 4:3, giữ chiều cao | **15×11.25 units**; mất **2.5 units mỗi bên** so với khung 20 units nếu căn giữa. |
| Giữ đầy đủ reference 20 units ở 4:3 | **Size 7.5**; thấy **20×15 units**. |
| Giữ chiều cao ở 20:9 | **25×11.25 units**. |
| Màn 960×540, nguồn 320×180, integer upscale | **3×**, phủ hết màn. |
| Màn 1280×800, integer upscale | **4×**, ảnh **1280×720**, viền **40 px trên/dưới**. |
| Màn 1024×768, integer upscale | **3×**, ảnh **960×540**, dư **32 px trái/phải và 114 px trên/dưới**. |
| Render target 320×180 so với 1920×1080 | Màn Full HD có **36 lần** số pixel; không suy ra 36 lần frame time. |

### Câu hỏi tự kiểm tra

1. Orthographic khác Perspective như thế nào khi đối tượng thay đổi khoảng cách theo trục Z?
2. Vì sao `orthographicSize = 5.625` cho reference 180 px với PPU 16?
3. Trên màn 4:3, vì sao giữ chiều cao có thể cắt lối đi ở mép trái/phải?
4. Tại sao tăng orthographic size ở màn hẹp giúp giữ đủ reference nhưng có thể khiến nhân vật nhỏ đi?
5. Chỉ đặt Camera Orthographic có tạo **RenderTexture 320×180** không?
6. Vì sao 1280×800 với nội dung 320×180 thường có viền trên/dưới khi integer upscale 4×?
7. Vì sao không gắn đồng thời Pixel Perfect Camera và script tự đổi orthographic size lên cùng camera?
8. PPU có thay được Canvas Scaler hoặc xử lý safe area cho HUD không?
9. Tại sao camera follow mượt theo subpixel vẫn có thể làm pixel art rung?
10. Vì sao giảm số pixel render 36 lần không bảo đảm FPS tăng 36 lần?

**Gợi ý:** (1) Orthographic không tự thu nhỏ vật thể theo chiều sâu. (2) `180/(2×16)`. (3) Width = `2×Size×aspect`. (4) Camera thấy nhiều vùng world hơn trong cùng khung output. (5) Không, size là world framing. (6) 180×4=720, còn dư 80 px theo chiều dọc. (7) Hai hệ cùng sở hữu camera framing. (8) Không, UI và world có hệ tham chiếu riêng. (9) Chuyển động không căn lưới pixel nguồn/đầu ra. (10) CPU, shader, overdraw, UI, shadow, texture và các buffer khác vẫn tiêu tốn tài nguyên.

## 13. Lỗi thường gặp và cách khắc phục

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Sprite lớn/nhỏ bất thường | PPU/Transform scale không nhất quán. | Kiểm tra Importer, world units và size Tilemap/Collider2D. |
| Màn 4:3 mất nội dung hai bên | Camera giữ chiều cao, aspect hẹp hơn 16:9. | Tính width world; cân nhắc fit width hoặc letterbox. |
| Pixel art bị nhòe ở màn không chia hết | Scale phân số, Bilinear, Upscale RT/pipeline chưa phù hợp. | Kiểm tra filter mode, integer scale, actual render target. |
| Pixel bị lệch/rung khi camera theo Player | Subpixel motion, Rigidbody2D/camera cập nhật không đồng bộ. | Xem interpolation, LateUpdate, pixel snapping và PPU. |
| Pixel Perfect Camera không giống bảng integer scale | Có Crop Frame, Stretch Fill, zoom hoặc RT mode khác. | Xem Inspector/package version và viewport thực tế. |
| Camera size thay đổi bất thường | Pixel Perfect Camera, Cinemachine hoặc script cùng điều khiển lens. | Chọn một chủ sở hữu framing cho camera. |
| Game world sắc nhưng chữ HUD mờ | UI đang render cùng low-res RT hoặc Canvas Scaler không phù hợp. | Cho text render theo UI output nếu thiết kế cần; kiểm tra font atlas. |
| Trên điện thoại nút Pause bị che | Chưa xét safe area, anchor lệch hoặc màn quá hẹp. | Device Simulator/thiết bị thật, Screen.safeArea. |
| Camera lộ khoảng trống ngoài Tilemap trên màn rộng | Bounds cũ tính theo reference width nhỏ. | Tính nửa width world của camera theo aspect hiện tại. |
| `Screen.SetResolution` không tạo pixel art như mong đợi | Thay đầu ra không đồng nghĩa ép internal render resolution. | Dùng Pixel Perfect Camera hoặc RenderTexture đúng thiết kế. |
| Input chọn nhầm object khi có letterbox | Mapping screen → viewport/RT sai. | Quy đổi tọa độ theo vùng camera thực sự render. |
| FPS không tăng dù render world thấp | CPU, 2D Light, UI, sprite batching hoặc post-processing chiếm chi phí. | So CPU/GPU frame time trong Profiler trên bản build đích. |

## Kết luận

Thiết kế camera 2D trong Unity đòi hỏi phân biệt **đơn vị world**, **Pixels Per Unit**, **khung nhìn Orthographic** và **độ phân giải render/đầu ra**. `Camera.orthographicSize` là **nửa chiều cao world**, nên khung nhìn ngang thay đổi theo aspect; muốn giữ toàn bộ khu vực gameplay cần một chính sách framing hoặc letterbox rõ ràng. Với pixel art, **reference resolution 320×180**, **PPU 16** và integer upscale có thể duy trì cạnh pixel sắc, nhưng việc render nội bộ đúng độ phân giải ấy cần Pixel Perfect Camera hoặc RenderTexture được cấu hình phù hợp, không chỉ chỉnh camera size. Khi kết hợp camera bounds, Tilemap, camera follow, UI Canvas Scaler, safe area và kiểm thử hiệu năng trên bản build đích, giao diện và thế giới 2D mới nhất quán trên nhiều màn hình.



