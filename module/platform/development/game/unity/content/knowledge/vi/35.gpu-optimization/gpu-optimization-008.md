# Kiểm soát texture, render texture và tài nguyên GPU trong Unity

Một scene Unity có hàng chục texture 4K, camera minimap xuất ra RenderTexture, UI dùng ảnh động và hai hiệu ứng hậu kỳ. Game vẫn có thể chạy ổn trong Editor nhưng bị giật hoặc thiếu bộ nhớ trên điện thoại vì **texture quá lớn, mipmap không phù hợp, nhiều render target giữ cùng lúc hoặc tài nguyên GPU không được giải phóng khi đổi scene**. Giảm số GameObject không giải quyết được những nút thắt này.

Bài thuộc chương **Tối ưu GPU** của module **GAME_UNITY**, phục vụ việc phát triển và phát hành game Unity với scene, GameObject, prefab, C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Trọng tâm là quản lý **texture được import**, **RenderTexture tạo lúc chạy** và **vòng đời các tài nguyên liên quan đến GPU**, dựa trên số đo chứ không chỉ nhìn chất lượng hình ảnh.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt kích thước file texture, bộ nhớ CPU và bộ nhớ GPU/driver khi chạy.
2. Ước lượng chi phí **kích thước, định dạng pixel, mipmap, MSAA và số render target**.
3. Thiết lập Texture Import Settings: **Max Size, Compression, Format, Mip Maps, Read/Write, sRGB, Filter Mode**.
4. Lựa chọn nén texture phù hợp theo platform và thử nghiệm chất lượng với asset thật.
5. Hiểu cách **mipmap streaming** giảm dữ liệu texture cần cư trú và giới hạn áp dụng.
6. Tạo, đổi kích thước và giải phóng **RenderTexture thường trú** qua một owner rõ ràng.
7. Dùng **RenderTexture.GetTemporary/ReleaseTemporary** cho tài nguyên trung gian trong pipeline phù hợp.
8. Hiểu khác biệt giữa Built-in Render Pipeline và cách quản lý RTHandle/Render Graph của SRP.
9. Tạo Texture2D runtime và giải phóng CPU-readable data khi không cần nữa.
10. Đo **Graphics/Memory Profiler, GPU Frame Time, Frame Debugger** và benchmark trên Player build.

## 2. Phân biệt file asset, CPU RAM và bộ nhớ GPU

Một ảnh PNG 4K nằm trên đĩa **không có nghĩa** lúc chạy GPU dùng đúng số byte bằng file PNG. Unity có thể nhập thành texture format khác, tạo mipmaps, giữ thêm bản dữ liệu đọc được ở CPU và tải lên bộ nhớ đồ họa.

~~~mermaid
flowchart TD
    A[Ảnh nguồn PNG/TGA/PSD] --> B[Texture Importer]
    B --> C[Định dạng phù hợp platform + mipmaps]
    C --> D[Build/AssetBundle/Addressables]
    D --> E[Load texture asset vào runtime]
    E --> F[Texture GPU đang cư trú]
    E --> G[Dữ liệu CPU-readable nếu cần]
    H[RenderTexture] --> I[GPU render targets + depth/MSAA]
    F --> J[Rendering / Sampling]
    I --> J
~~~

| Loại dữ liệu | Ví dụ | Cần kiểm soát |
| --- | --- | --- |
| **Source asset** | PNG/JPEG 4096×4096 trong repository | Quy trình art, độ phân giải gốc |
| **Imported/build data** | Texture đã nén theo Android/PC | Dung lượng build, tải asset, chất lượng |
| **GPU texture storage** | Mip levels đang cư trú, texture arrays, cube faces | VRAM/graphics memory, bandwidth |
| **CPU-side texture data** | Texture có `Read/Write Enabled`, pixel arrays | RAM, GC/Native memory và upload |
| **RenderTexture** | Minimap, camera feed, hậu kỳ, shadow/capture buffer | Kích thước, color/depth format, MSAA, lifetime |
| **Temporary render target** | Buffer trung gian của một pass | Lifetime theo pass, alias/reuse khi pipeline hỗ trợ |

Trên một số thiết bị có **unified memory**, CPU và GPU có thể dùng cùng vùng RAM vật lý, nhưng vẫn có chi phí resident data, driver allocation và băng thông. Đừng đồng nhất tất cả thống kê với “VRAM rời” như trên GPU desktop.

**Kết luận thực tế:** giảm kích thước file PNG chỉ giúp nguồn/build ở một vài giai đoạn; để giảm memory khi chạy, phải kiểm tra **imported format, mipmaps đang cư trú, read/write copies và RenderTextures**.

## 3. Công thức ước lượng kích thước texture

Với texture không nén, ước lượng một mip level:

\[
B = \text{width} \times \text{height} \times
\frac{\text{bits per pixel}}{8}.
\]

Với RGBA32/32 bpp:

| Texture | Mip 0 | Chuỗi mip hoàn chỉnh, xấp xỉ |
| --- | ---: | ---: |
| 512×512 | 1 MiB | 1,33 MiB |
| 1024×1024 | 4 MiB | 5,33 MiB |
| 2048×2048 | 16 MiB | 21,33 MiB |
| 4096×4096 | 64 MiB | 85,33 MiB |

Các số ở trên dùng **MiB = 1.048.576 bytes**, giả định 32 bpp và **không tính metadata, alignment, CPU copies, driver overhead**. Với texture 2D vuông có mipmap đầy đủ, tổng số pixel xấp xỉ \(1 + \frac14 + \frac1{16}+\dots\), tức **4/3 lần mip gốc**.

### Định dạng nén theo block

Với block compression, không được lấy chiều rộng × chiều cao × số bit/pixel gần đúng khi texture quá nhỏ hoặc kích thước không chia hết block. Công thức cấp block:

\[
B \approx
\left\lceil\frac{W}{b_w}\right\rceil
\left\lceil\frac{H}{b_h}\right\rceil
(\text{bytes/block}).
\]

Ví dụ lý thuyết:

- **BC1** thường dùng block 4×4, 8 bytes/block, xấp xỉ **4 bpp**.
- **BC3** dùng block 4×4, 16 bytes/block, xấp xỉ **8 bpp**.
- **ASTC 4×4** dùng 16 bytes/block, tương đương **8 bpp**.
- **ASTC 8×8** dùng 16 bytes/block, tương đương **2 bpp**.

Cùng một texture 2048×2048 có thể chiếm rất khác nhau tùy **format được chọn trong build đích**, alpha, số mip levels và cách nạp thực tế. Các định dạng này **không có cùng khả năng hỗ trợ trên mọi GPU**; cần kiểm tra import override và hardware target.

### Cubemap, array, volume texture

- **Cubemap:** sáu mặt, gần sáu lần số texels của một mặt cùng định dạng, chưa kể mipmaps.
- **Texture2DArray:** nhiều layer, chi phí tăng theo số layer và mip levels.
- **Texture3D:** kích thước tăng theo cả **chiều sâu**; một LUT nhỏ khác hẳn volume texture 256³.
- **Normal maps, HDR maps:** có thể dùng format/precision khác albedo và dễ tốn memory hơn hình xem trước.

Dùng phép tính làm **ước lượng trước khi build**, rồi xác nhận bằng profiler/graphics capture vì allocator và residency thực tế khác mô hình đơn giản.

## 4. Phân loại texture trước khi tối ưu

Không nên giảm toàn bộ texture về 512 chỉ vì điện thoại thiếu RAM. Mỗi nhóm có yêu cầu hình ảnh và đường sử dụng khác nhau:

| Nhóm | Yêu cầu chính | Chính sách khởi đầu |
| --- | --- | --- |
| Albedo/terrain props | Chi tiết theo khoảng cách camera | Mipmap + compression theo platform |
| Normal map | Vector normal không bị biến dạng nhiều | Import dạng Normal Map, format tương thích |
| Mask/roughness/metallic | Dữ liệu tuyến tính, độ chính xác kênh | Kiểm tra sRGB, channel packing, artefact |
| UI icon/font atlas | Chữ/biểu tượng sắc nét | Atlas và kích thước theo DPI; mipmap tùy mục đích |
| Skybox/reflection cubemap | Nhiều mặt và cấp mip | Format HDR/phù hợp, resolution budget |
| Terrain splat/array | Nhiều layer | Kiểm soát số layer, resolution và streaming |
| Minimap/portal/monitor | Texture tạo từ camera lúc chạy | RenderTexture theo kích thước thực cần |
| Post-processing | Color/depth intermediate | Target tạm, precision, MSAA theo pass |
| Screenshot/runtime thumbnail | Có thể cần đọc pixel ở CPU | Chỉ giữ readable data trong thời gian cần |

**Ưu tiên đo những texture lớn nhất đang cư trú**, không chỉ asset có file nguồn nặng nhất. Một prefab đã biến mất khỏi scene nhưng vẫn bị Material/RawImage/global reference giữ có thể khiến texture chưa giải phóng như dự kiến.

## 5. Texture Import Settings quyết định nhiều hơn ảnh nguồn

Trong Inspector của một Texture asset, xem các trường import và **Platform-specific Overrides**. Tên và tính năng có thể thay đổi theo Unity version.

| Thiết lập | Ảnh hưởng | Điều cần lưu ý |
| --- | --- | --- |
| **Max Size** | Giới hạn độ phân giải texture sau import | Giảm dimension thường giảm memory theo bình phương |
| **Compression/Format** | Số bytes/block và chi phí truyền/tải | Chọn theo platform + chất lượng |
| **Generate Mip Maps** | Thêm mip levels cho nhiều khoảng cách | Tăng tổng dữ liệu; hữu ích giảm aliasing |
| **Streaming Mip Maps** | Cho phép quản lý mip cư trú theo ngân sách khi hỗ trợ | Không áp dụng tự động cho mọi texture type |
| **Read/Write Enabled** | Cho phép CPU đọc/sửa dữ liệu texture | Có thể giữ thêm CPU-side data, tăng memory |
| **sRGB (Color Texture)** | Cách lấy mẫu dữ liệu màu | Không dùng gamma màu cho mask/normal data |
| **Filter Mode** | Point/Bilinear/Trilinear | Ảnh hưởng độ sắc/aliasing, sampling |
| **Aniso Level** | Chất lượng texture nhìn xiên | Có thể tăng chi phí sampling/bandwidth |
| **Texture Type** | Default, Normal Map, Sprite, v.v. | Ảnh hưởng import/format/sampling |
| **Alpha handling** | Kênh trong suốt/cắt alpha | Chọn format phù hợp; tránh viền/artefact |

### Ví dụ giảm kích thước

Một texture RGBA32 4096² không mip chiếm **64 MiB** theo mô hình thô. Giảm Max Size xuống 2048², cùng format, chỉ còn **16 MiB** cho mip 0 — tức **25% kích thước cũ**. Nếu texture phủ nửa màn hình ở khoảng cách rất gần, giảm resolution có thể làm mờ hình; nếu chỉ dùng cho vật nhỏ ở xa, khác biệt có thể khó nhận thấy.

**Quy trình đúng:** thay một nhóm asset, build lại, so GPU/CPU memory và **ảnh thực ở góc camera gần nhất**. Không dựa vào thumbnail trong Inspector làm tiêu chuẩn duy nhất.

## 6. Nén texture theo nền tảng: chất lượng và hỗ trợ phần cứng

Compression có thể giảm graphics memory và bandwidth, nhưng chọn sai format có thể dẫn đến **quality thấp, format không được hỗ trợ hoặc Unity phải dùng fallback** làm thay đổi chi phí.

| Nền tảng/nhóm | Format thường được cân nhắc | Điều phải xác minh |
| --- | --- | --- |
| Desktop GPU hỗ trợ BC formats | BC1, BC3, BC7 tùy nội dung | Alpha, chất lượng, khả năng GPU/graphics API |
| Android | ETC2 hoặc ASTC trên GPU hỗ trợ | Thiết bị mục tiêu, GPU family, compression fallback |
| iOS | ASTC trên các thiết bị hỗ trợ | iOS/device minimum và build target |
| HDR texture | BC6H/HDR-capable format khác khi hỗ trợ | Precision, tonemapping, GPU compatibility |
| Normal/data maps | Format nén chuyên phù hợp | Sai lệch normal, banding, channel correctness |
| UI có alpha sắc nét | Format giữ biên chữ/icon phù hợp | Artefact vùng trong suốt, aliasing |

**Bảng chỉ là danh sách lựa chọn thường gặp, không phải một bảng hỗ trợ tuyệt đối.** Nhiều project có target platform trải rộng; kiểm tra tài liệu đúng Unity version, Importer UI, build report và **hardware thật** trước khi chọn.

### Cách so chất lượng

1. Chọn texture đại diện: một albedo vải, một normal map, một icon có alpha và một surface kim loại.
2. Giữ **Max Size giống nhau**, chỉ đổi format/quality để cô lập biến.
3. Chụp ảnh tại khoảng cách gần và xa với cùng camera/lighting.
4. Kiểm tra dải màu mịn (banding), block artefacts, góc nhìn xiên, viền alpha và normal detail.
5. So imported size và graphics memory trên Player build; không chỉ dựa vào file nguồn.

Nếu một format không được target hỗ trợ, Unity có thể áp dụng đường fallback khác. Hãy đo **format thực trong Player**, không chỉ tên format mong muốn trên asset import.

## 7. Mipmaps và mipmap streaming

Mipmaps là các bản thu nhỏ liên tiếp của texture, giúp sampling ở khoảng cách xa ổn định và hạn chế aliasing. Chúng tốn thêm dữ liệu nếu tất cả levels đều cư trú, nhưng có thể giảm bandwidth và chất lượng filter ở màn xa.

### Khi nào bật mipmaps?

- **Thường nên bật** cho albedo/normal map của vật thể 3D thay đổi khoảng cách với camera.
- **Cần đánh giá riêng** cho UI được vẽ ở kích thước cố định, pixel art hoặc atlas có yêu cầu đặc biệt.
- Với texture render target, mipmaps chỉ cần nếu **shader/pass thực sự sample các cấp mip**, không phải mặc định mọi RenderTexture đều cần.

### Streaming Mip Maps

Khi hỗ trợ, mipmap streaming chọn các mức chi tiết cần cư trú theo camera/sampling/texture usage và ngân sách đã cấu hình. Điều này có thể giảm memory so với giữ toàn bộ full-resolution mip chain mọi lúc.

~~~mermaid
flowchart LR
    A[Texture có mipmaps + streaming enabled] --> B[Camera và yêu cầu hiển thị]
    B --> C[Mức mip mong muốn]
    C --> D[Streaming budget / loading]
    D --> E[Những mip levels đang cư trú]
    E --> F[GPU sampling]
~~~

**Cần phân biệt:**

- Streaming mipmaps **không biến mọi texture thành asset tải qua internet**.
- Streaming **không làm Texture2D 4K có chất lượng 4K khi chỉ giữ mip thấp**. Nếu budget quá nhỏ, bề mặt có thể mờ trước khi dữ liệu tải lên.
- Khả năng hỗ trợ phụ thuộc texture type, import settings, pipeline và Unity version. Không tự suy rằng cubemap/RenderTexture/runtime-generated Texture2D dùng cùng cơ chế.
- Quá nhiều texture streaming cùng lúc có thể tạo **texture upload/I/O spikes**; hãy theo dõi profiler và chính sách upload budget.
- Không chỉ nhìn **total texture asset size**; cần quan sát resident mip levels, graphics memory và cảm giác hình khi xoay camera nhanh.

### Khi nào không cần streaming?

Các icon HUD luôn cần full resolution, texture đặc thù của một popup hiếm mở hoặc một texture nhỏ có thể đơn giản hơn khi quản lý lifetime theo menu/scene. Streaming hữu ích nhất khi asset đủ lớn và mức chi tiết yêu cầu thay đổi đáng kể theo camera.

## 8. Read/Write Enabled: bản sao CPU không tự biến mất

Một số workflow cần `Texture2D.GetPixels`, `SetPixels`, xử lý ảnh CPU, sinh thumbnail hoặc đọc dữ liệu height map. Nhưng nhiều material chỉ cần **GPU sampling**; chúng không cần texture readable từ C#.

### Với texture import sẵn

Nếu mã không bao giờ gọi API đọc/sửa pixel CPU, hãy xem có thể **tắt Read/Write Enabled** trên texture đó hay không. Khi bật, Unity có thể giữ thêm dữ liệu ở memory CPU, làm tăng memory footprint ngoài dữ liệu GPU.

**Không tắt mù quáng:** hệ runtime paint, CPU-side sampling, mesh generation hoặc tính collision từ pixel có thể cần dữ liệu này. Tắt sẽ làm `GetPixels`/`GetPixel` không còn khả dụng theo cách đã lập trình.

### Với texture sinh lúc chạy

Sau khi tạo và upload texture, nếu không cần sửa/đọc CPU nữa, có thể gọi:

~~~csharp
generatedTexture.Apply(
    updateMipmaps: false,
    makeNoLongerReadable: true);
~~~

Điều này cho phép Unity giải phóng bản dữ liệu CPU-readable của texture, nhưng **không giải phóng GPU texture**; shader vẫn cần ảnh để render. Sau đó không được kỳ vọng `SetPixels`/`GetPixels` hoạt động trên texture ấy.

**Cần nhớ:** `Apply` có thể tạo CPU/GPU upload cost. Không tạo Texture2D rồi `Apply` hàng trăm lần mỗi frame nếu không có nhu cầu thực; phân biệt giá trị cần update động với ảnh dùng lâu dài.

## 9. RenderTexture: chọn color, depth, MSAA và resolution

`RenderTexture` là mục tiêu GPU để camera hoặc shader pass ghi ảnh. Khác ảnh được import sẵn, nó thường cần bộ nhớ **cho framebuffer/render target và có thể kèm depth/stencil**. Chọn descriptor quyết định phần lớn chi phí.

| Thuộc tính | Tác động |
| --- | --- |
| **width/height** | Số pixel; tăng mỗi chiều gấp đôi thường tăng số pixel gấp bốn |
| **color format/graphicsFormat** | Bytes/pixel, HDR/LDR, precision và hỗ trợ phần cứng |
| **depth/stencil** | Attachment bổ sung, có thể chiếm memory/bandwidth lớn |
| **msaaSamples** | Lưu nhiều sample/pixel và có thể cần resolve target |
| **useMipMap / autoGenerateMips** | Thêm mip storage và chi phí tạo mip nếu cần |
| **randomWrite / UAV** | Phục vụ compute shader ở format/graphics API hỗ trợ |
| **dimension / volumeDepth** | 2D/array/cubemap/3D và nhiều slices |
| **dynamicScale/RTHandle policy** | Kích thước biến theo render scale, camera và pipeline |

### Một phép tính minh họa ở Full HD

Với **1920×1080**, RenderTexture RGBA8/32 bpp, không mip:

\[
1920 \times 1080 \times 4 =
8\,294\,400\ \text{bytes} \approx 7.91\ \text{MiB}.
\]

Nếu thêm depth/stencil 32 bits/pixel, riêng attachment đó có thể thêm cỡ **7,91 MiB** theo mô hình thô. Nếu màu ở dạng RGBA16F (64 bpp), một target màu không MSAA xấp xỉ **15,82 MiB**. Với **4× MSAA**, color storage có thể tăng theo số sample và còn có resolve/depth surfaces tùy pipeline.

**Đây không phải con số VRAM chính xác của một GPU.** Tile-based GPUs, transient/memoryless attachments, render passes, alignment và allocator có thể cho hành vi khác. Dùng công thức để thấy thứ tự chi phí, rồi đo trên target.

### Vì sao render scale có tác dụng lớn?

Nếu một effect có chiều rộng và chiều cao đều bằng **75%** kích thước gốc, số pixel bằng:

\[
0.75 \times 0.75 = 0.5625.
\]

Nó cần khoảng **56,25% số pixel** so với bản full-size, tức giảm gần **43,75% pixel work/storage lý thuyết** cho những target thật sự scale theo tỉ lệ này. **Không có nghĩa toàn GPU frame time tự giảm 43,75%**: geometry, CPU, texture sampling và các pass full-resolution khác vẫn tồn tại.

## 10. Tạo RenderTexture thường trú với owner rõ ràng

Minimap là ví dụ phù hợp cho **RenderTexture thường trú**: một camera phụ vẽ vào texture, UI RawImage dùng kết quả. Ta chỉ tạo target khi panel active và **release khi panel bị đóng hoặc scene unload**.

### MinimapRenderTargetOwner.cs

~~~csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class MinimapRenderTargetOwner : MonoBehaviour
{
    [SerializeField] private Camera minimapCamera;
    [SerializeField] private RawImage minimapImage;
    [SerializeField, Min(64)] private int baseWidth = 512;
    [SerializeField, Min(64)] private int baseHeight = 512;
    [SerializeField, Range(0.25f, 1f)] private float renderScale = 1f;

    private RenderTexture ownedTarget;
    private RenderTexture previousCameraTarget;

    private void OnEnable()
    {
        if (minimapCamera == null)
        {
            Debug.LogError("Chưa gán minimapCamera.", this);
            return;
        }

        previousCameraTarget = minimapCamera.targetTexture;
        RebuildTarget();
    }

    public void Configure(int width, int height, float scale)
    {
        baseWidth = Mathf.Max(64, width);
        baseHeight = Mathf.Max(64, height);
        renderScale = Mathf.Clamp(scale, 0.25f, 1f);

        if (isActiveAndEnabled && minimapCamera != null)
            RebuildTarget();
    }

    private void RebuildTarget()
    {
        ReleaseTarget();

        int width = Mathf.Max(
            1, Mathf.RoundToInt(baseWidth * renderScale));
        int height = Mathf.Max(
            1, Mathf.RoundToInt(baseHeight * renderScale));

        var descriptor = new RenderTextureDescriptor(
            width, height, RenderTextureFormat.ARGB32, 16)
        {
            msaaSamples = 1,
            useMipMap = false,
            autoGenerateMips = false
        };

        ownedTarget = new RenderTexture(descriptor)
        {
            name = "Minimap_RuntimeRT",
            filterMode = FilterMode.Bilinear,
            wrapMode = TextureWrapMode.Clamp
        };

        if (!ownedTarget.Create())
        {
            Debug.LogError("Không tạo được RenderTexture.", this);
            Destroy(ownedTarget);
            ownedTarget = null;
            return;
        }

        minimapCamera.targetTexture = ownedTarget;
        if (minimapImage != null)
            minimapImage.texture = ownedTarget;
    }

    private void ReleaseTarget()
    {
        if (ownedTarget == null)
            return;

        if (minimapCamera != null &&
            minimapCamera.targetTexture == ownedTarget)
            minimapCamera.targetTexture = previousCameraTarget;

        if (minimapImage != null &&
            minimapImage.texture == ownedTarget)
            minimapImage.texture = null;

        ownedTarget.Release();
        Destroy(ownedTarget);
        ownedTarget = null;
    }

    private void OnDisable()
    {
        ReleaseTarget();
        previousCameraTarget = null;
    }
}
~~~

### Tại sao phải detach trước khi Release?

- `Camera.targetTexture` giữ reference đến target. Nếu camera vẫn cố render vào một RenderTexture bị giải phóng, UI có thể bị đen hoặc phát cảnh báo.
- `RawImage.texture` phải trỏ vào tài nguyên còn sống. Clear reference giúp UI không giữ mục tiêu đã bị Destroy.
- `RenderTexture.Release()` giải phóng native GPU resources bên dưới khi thích hợp; `Destroy(ownedTarget)` hủy Unity object do script tạo. **Chỉ Release mà không Destroy** không phải lúc nào cũng là quản lý vòng đời đầy đủ cho object `new RenderTexture`.
- `RebuildTarget` được gọi khi cần đổi kích thước, không ở mỗi frame. Nếu minimap chỉ hiển thị 256×256 trên màn hình, đừng render một RT 4K mà không có lý do.
- Mẫu giả định **camera/minimap thuộc owner riêng**: không có script khác đồng thời thay `targetTexture`. Nếu dự án có nhiều owner, cần một camera output manager để tránh restoration sai.

**Không phải mọi camera đều cần depth buffer 16 bit.** Nếu chỉ render một quad 2D không dùng depth test, có thể thử descriptor không depth; với minimap vẽ geometry 3D có vật thể che nhau, phải kiểm tra depth cần thiết. Chọn depth/MSAA theo yêu cầu hình ảnh, không copy mọi descriptor mặc định.

### Khi đổi độ phân giải hoặc scale

Mẫu có `Configure` để thay size rõ ràng. Nếu UI đổi resolution/orientation, component gọi phương thức này khi kích thước **thực sự thay đổi**, không phải liên tục trong `Update`. Khi camera dùng pipeline có dynamic resolution/RTHandle riêng, nên dùng API pipeline thay vì tự tạo target không phối hợp.

## 11. Tài nguyên tạm: GetTemporary và ReleaseTemporary

Nhiều hiệu ứng hậu kỳ cần một target chỉ tồn tại trong **một pass hoặc một frame**. Trong workflow Built-in phù hợp, `RenderTexture.GetTemporary` và `RenderTexture.ReleaseTemporary` giúp dùng pool/tái sử dụng allocation thay vì `new RenderTexture`/`Destroy` liên tục.

### Ví dụ chỉ cho Built-in Render Pipeline

`OnRenderImage` là callback hậu kỳ của **Built-in Render Pipeline**; không nên copy nguyên nó vào URP/HDRP và kỳ vọng được gọi.

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Camera))]
public sealed class BuiltInTemporaryBlitEffect : MonoBehaviour
{
    [SerializeField] private Material effectMaterial;

    private void OnRenderImage(
        RenderTexture source, RenderTexture destination)
    {
        if (effectMaterial == null)
        {
            Graphics.Blit(source, destination);
            return;
        }

        RenderTextureDescriptor desc = source.descriptor;
        desc.depthBufferBits = 0;
        desc.msaaSamples = 1;
        desc.useMipMap = false;
        desc.autoGenerateMips = false;

        RenderTexture temporary =
            RenderTexture.GetTemporary(desc);

        try
        {
            Graphics.Blit(source, temporary, effectMaterial);
            Graphics.Blit(temporary, destination);
        }
        finally
        {
            RenderTexture.ReleaseTemporary(temporary);
        }
    }
}
~~~

**Nhận xét quan trọng:**

- Code trên có **hai lệnh Blit**; chúng có chi phí GPU. Đây là mẫu quản lý buffer trung gian, **không phải một kỹ thuật tự làm hiệu ứng nhanh hơn**. Nếu pass có thể vẽ thẳng vào destination theo yêu cầu hiệu ứng, nên thử giảm buffer/blit.
- `GetTemporary` có thể trả allocation từ pool; `ReleaseTemporary` thông báo trả lại cho pool, **không hứa VRAM giảm ngay trong Memory Profiler**.
- Dùng `try/finally` để trả target kể cả khi một lệnh trong pass ném exception trên đường C#.
- Không giữ tham chiếu `temporary` vào field hay `RawImage` dùng sang frame sau; nó thuộc scope tạm và có thể được tái sử dụng.
- Khi thật sự cần depth, format hoặc dynamic scale riêng, descriptor phải phản ánh đúng pass; **không tự giữ nguyên MSAA/depth từ source** nếu pass trung gian không dùng.
- `Graphics.Blit` không hợp lệ cho mọi cặp format/render target/graphics API; xác minh shader, sRGB và khả năng xử lý MSAA của target.

**Quy tắc:** resource tạm phải có **đúng một owner/lifetime**. Không tự tạo RenderTexture thường trú cho từng lần OnRenderImage rồi quên giải phóng; ngược lại, không giữ RenderTexture từ GetTemporary làm tài nguyên cache dài hạn.

## 12. URP/HDRP, RTHandle và Render Graph: đừng trộn vòng đời

Dự án Unity có thể dùng Built-in, Universal Render Pipeline hoặc High Definition Render Pipeline. Cách tạo và quản lý target trong SRP có thể khác đáng kể và **thay đổi theo phiên bản Unity/package**.

| Pipeline/workflow | Quy tắc áp dụng |
| --- | --- |
| **Built-in** | Camera.targetTexture, `OnRenderImage`, `Graphics.Blit` và temporary RT trong những bối cảnh tương thích |
| **URP renderer features/passes** | Theo API renderer pass/RenderGraph của **phiên bản URP** đang dùng |
| **HDRP custom pass** | Theo hệ Custom Pass, buffers/RTHandles của HDRP |
| **RTHandle persistent** | Owner giữ handle qua các frame và gọi `Release()` khi không còn cần |
| **Render Graph transient textures** | Graph quản lý lifetime/aliasing theo pass; không giữ handle transient như asset thường trú |
| **Camera stacking/XR** | Có thể tăng target, slices, format và nhu cầu nhiều camera/eye |

**Lỗi phổ biến:** tạo RenderTexture ở `ScriptableRenderPass.Execute` cho mỗi camera/frame, không release khi pass kết thúc. Kết quả có thể là memory tăng, thiếu texture, graphics errors hoặc frame spike. Trong Render Graph, phải dùng hệ **resource declarations và lifetime** của graph; không tự giữ transient graph textures để dùng ở frame sau.

### Câu hỏi trước khi tạo target mới

1. Đây là **camera output nhiều frame** hay **pass trung gian một frame**?
2. Ai là owner: MonoBehaviour, renderer feature, camera stack, RTHandle system hay Render Graph?
3. Khi scene unload, đổi resolution, chuyển quality tier hoặc tắt effect, ai release?
4. Target có cần HDR, depth, stencil, mipmaps, MSAA, UAV hoặc XR slices không?
5. Có thể **tái sử dụng target có sẵn của pipeline** thay vì tạo buffer mới không?
6. Có test trên đúng bản URP/HDRP và graphics API của build đích chưa?

**Không dùng mã Built-in `OnRenderImage` như ví dụ chung cho mọi pipeline.** Trong SRP, ưu tiên API của package đúng phiên bản và tránh đo CPU scope quanh pass rồi tưởng đã đo toàn bộ GPU.

## 13. Tạo Texture2D runtime mà không giữ dữ liệu CPU mãi mãi

Ví dụ game cần tạo một ảnh gradient 256×256 một lần để hiển thị trong `RawImage`. Sau khi upload, UI chỉ cần sampling GPU, nên có thể làm texture không còn readable.

### RuntimeThumbnailOwner.cs

~~~csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class RuntimeThumbnailOwner : MonoBehaviour
{
    [SerializeField] private RawImage previewImage;
    [SerializeField, Range(16, 512)] private int textureSize = 256;

    private Texture2D ownedTexture;
    private Texture previousTexture;

    private void OnEnable()
    {
        if (previewImage == null)
            return;

        previousTexture = previewImage.texture;

        int side = Mathf.Clamp(textureSize, 16, 512);
        Color32[] pixels = new Color32[side * side];

        for (int y = 0; y < side; y++)
        {
            for (int x = 0; x < side; x++)
            {
                byte value = (byte)(
                    255f * x / Mathf.Max(1, side - 1));

                pixels[y * side + x] =
                    new Color32(value, (byte)(255 - value), 150, 255);
            }
        }

        ownedTexture = new Texture2D(
            side, side, TextureFormat.RGBA32,
            mipChain: false, linear: false);

        ownedTexture.name = "RuntimeThumbnail";
        ownedTexture.SetPixels32(pixels);

        // Upload một lần; không cần GetPixels/SetPixels nữa.
        ownedTexture.Apply(
            updateMipmaps: false,
            makeNoLongerReadable: true);

        previewImage.texture = ownedTexture;
    }

    private void OnDisable()
    {
        if (previewImage != null &&
            previewImage.texture == ownedTexture)
            previewImage.texture = previousTexture;

        if (ownedTexture != null)
        {
            Destroy(ownedTexture);
            ownedTexture = null;
        }

        previousTexture = null;
    }
}
~~~

### Phân tích

- `Color32[]` là **allocation CPU tạm**. Với 256² pixel nó còn nhỏ, nhưng sinh texture lớn cho hàng trăm items sẽ tăng GC/memory/CPU upload.
- `Apply(false, true)` cho phép Unity bỏ CPU-readable data của Texture2D, không phải bỏ GPU texture.
- `Destroy(ownedTexture)` giải phóng resource do script tạo khi panel bị tắt; không hủy shared asset texture được import từ dự án.
- Script khôi phục texture trước đó của `RawImage` **nếu** RawImage vẫn đang dùng resource thuộc owner này; không ghi đè texture mới do hệ khác thay giữa chừng.
- Mẫu dành cho ảnh tạo một lần; nếu nội dung thay đổi mỗi frame, cần chính sách update/data buffer khác và đo chi phí upload.
- Vì `OnEnable` có thể được gọi lại khi mở popup, nếu bạn cần giữ ảnh đã sinh để dùng nhiều lần thì **cache có chủ sở hữu, size budget và chính sách giải phóng** thay vì tạo lại mỗi lần bật panel.

**Không gọi API Texture2D/RenderTexture của Unity từ worker thread tùy tiện**; sinh mảng pixel C# có thể tách ra khi cần, nhưng việc tạo/upload UnityEngine.Texture phải tuân theo thread constraints và API của phiên bản dự án.

## 14. Tham chiếu tài nguyên: Release không phải lúc nào cũng giảm memory ngay

Tài nguyên GPU có thể còn sống vì **reference hoặc owner** khác giữ nó:

~~~text
Asset được load từ Addressables
    |
    +-- Material.mainTexture
    +-- RawImage.texture
    +-- Camera.targetTexture
    +-- Shader global texture
    +-- Script field/cache
    +-- Render pipeline / pass state
~~~

### Asset được load sẵn

- Texture asset trong scene/prefab/material có lifecycle gắn với references và resource management của Unity.
- Khi dùng Addressables, phải gọi API **Release đúng handle/instance do owner sở hữu** khi không còn dùng. `SetActive(false)` hoặc bỏ texture khỏi RawImage **không tự Release Addressables handle**.
- Khi nhiều hệ dùng cùng asset, không release sớm đến mức hệ khác mất texture. Tách owner và reference policies trước khi triển khai unload.
- `Resources.UnloadUnusedAssets` là operation tốn chi phí và phụ thuộc trạng thái references; không dùng mỗi frame để “dọn VRAM”. Cần đo và đặt ở thời điểm phù hợp nếu thực sự cần.

### Resource tạo bằng new

- `new Texture2D` / `new RenderTexture` tạo UnityEngine objects có native/GPU resources; khi owner kết thúc, **Destroy** chúng theo chính sách lifecycle.
- RenderTexture còn cần kiểm soát trạng thái **Create/Release** và các references như camera/RawImage.
- Tài nguyên tạm dùng `GetTemporary/ReleaseTemporary`, không phải Destroy như một owner RenderTexture mới.
- RTHandle/pipeline resources dùng API release của **chính hệ quản lý đó**, không gắn mọi loại resource vào một hàm Destroy chung.

### Không nhầm release với một đồ thị GPU memory lập tức giảm

Driver có thể cache/reuse allocation, Unity có thể chưa hoàn tất frame GPU đang dùng resource, asset cache còn refs, và GPU/CPU memory metrics có độ trễ. Vì vậy, hãy đo **memory ổn định qua nhiều vòng load/unload**, so reference counts/asset handles và ghi rõ cách thu số liệu, thay vì nhìn một sample ngay sau `Destroy`.

## 15. Giảm bandwidth, overdraw và số render target

Giảm VRAM không tự động giải quyết mọi vấn đề GPU. Một texture nhỏ hơn có thể giảm memory nhưng nếu material trong suốt phủ toàn màn hình nhiều lần, **GPU vẫn bận fragment shading/overdraw**.

| Triệu chứng | Cách tiếp cận | Đánh đổi cần đo |
| --- | --- | --- |
| RT color quá lớn | Giảm resolution/render scale | Chất lượng text, cạnh và hiệu ứng |
| Nhiều full-screen passes | Hợp nhất/bỏ pass không cần | Khả năng tái sử dụng/bảo trì shader |
| MSAA trên nhiều intermediate RT | Chỉ bật nơi thật sự cần | Chất lượng cạnh, resolve cost |
| HDR buffer không cần thiết | Dùng LDR format nếu nội dung cho phép | Dải màu, bloom/tonemapping |
| Depth/stencil không sử dụng | Loại attachment trong pass được phép | Depth testing/occlusion |
| Texture 4K ít khi đến gần camera | Max Size/mipmap streaming hợp lý | Chi tiết ở góc gần |
| Nhiều texture variant | Atlas/array/packing khi phù hợp | Batching, mip bleeding, asset workflow |
| Transparent UI/VFX phủ màn hình | Giảm số lớp, vùng phủ, shader cost | Hiệu quả thị giác và readability |

**Atlas không miễn phí:** một atlas quá lớn có thể giữ nhiều vùng ảnh không dùng trong memory; các mip levels gần biên atlas có thể gây bleeding nếu padding sai. `Texture2DArray` hỗ trợ nhiều lớp cùng cấu trúc/format nhưng cũng giữ storage theo số layers. Quyết định theo **batching/asset lifetime và memory**, không chỉ số material.

**Dynamic resolution** có thể giảm GPU pixel cost khi cần, nhưng không làm mọi texture asset 4K tự giảm resident memory. Nó chủ yếu ảnh hưởng **render targets/pass được phép scale**, còn texture import/streaming là bài toán khác.

## 16. Đo đúng bằng Profiler, Frame Debugger và công cụ GPU

### Bộ công cụ cần phối hợp

| Công cụ | Điều có thể kiểm tra | Giới hạn |
| --- | --- | --- |
| **Unity Profiler – Rendering/Memory** | Graphics resource counts/memory trends tùy Unity version | Không nhất thiết phản ánh chính xác mọi driver VRAM allocation |
| **Memory Profiler package** | Texture assets, native memory, references/lifetime | Có thể cần kết hợp GPU-specific profiler |
| **Frame Debugger** | Render passes, render targets, draw calls và trạng thái render | Không phải phép đo GPU thời gian chính xác cho từng pass |
| **GPU Profiler/GPU frame capture** | GPU frame time, shader/pass cost khi hỗ trợ | Khả năng hỗ trợ tùy GPU/graphics API |
| **RenderDoc / Xcode GPU / Android GPU Inspector** | Frame capture, GPU resources và platform-specific metrics | Cần cấu hình/toolchain theo thiết bị |
| **Build report / AssetBundle analysis** | Kích thước asset/build, texture compression output | Build size không đồng nghĩa memory khi chạy |
| **Telemetry nội bộ** | Số camera, RT, size, quality, unload count | Không nên biến log mỗi frame thành chi phí lớn |

### Quy trình đo đề xuất

1. Ghi **Unity version, render pipeline/package version, graphics API, platform và thiết bị**.
2. Chạy **Development Player** trên target, dùng resolution và quality thực tế. Warm-up trước khi capture.
3. Ghi baseline **GPU frame time**, peak graphics/native memory, số RT và số draw calls ở scene đại diện.
4. Tạo một kịch bản stress: mở minimap, mở inventory, bật hậu kỳ, chuyển level hai lần.
5. Dùng Frame Debugger xác nhận camera/pass nào tạo render target và có cần target đó không.
6. Thử chỉ **một thay đổi**: giảm Max Size của một nhóm asset hoặc giảm kích thước minimap RT.
7. Build lại, đo cùng đường camera/gameplay. So cả memory và **visual quality**.
8. Tắt scene/effect, đọc lại sau vài frame và sau một chu kỳ ổn định; kiểm tra số reference và handle chưa release.
9. Làm tương tự trên cấu hình mobile thấp nhất cần hỗ trợ.
10. Chỉ chốt lựa chọn khi **đạt ngân sách và không tạo artefact/bug gameplay**.

### Đọc đúng kết quả A/B

Nếu bộ texture giảm 30 MiB theo phép tính importer nhưng Memory Profiler chỉ giảm 18 MiB, có thể do texture streaming, residency, driver allocation hoặc shared asset refs. Không tự coi kết quả đo là lỗi rồi thêm `UnloadUnusedAssets` vô hạn. Kiểm tra **đường đo, độ ổn định, texture format thực và lifetime**.

## 17. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xác minh |
| --- | --- | --- |
| Texture 4K làm mobile thiếu memory | Max Size quá lớn, format không phù hợp | Platform override, profile trên device |
| Texture đẹp trong Editor, vỡ hình ở build | Nén/format override khác | A/B chất lượng trên Player |
| Texture không đọc được `GetPixels` | Read/Write tắt hoặc đã Apply makeNoLongerReadable | Kiểm tra import/runtime lifecycle |
| Memory CPU cao dù texture GPU cần thiết | Read/Write Enabled giữ CPU copy | Tắt nếu không dùng, đo Memory Profiler |
| Texture xa bị răng cưa | Thiếu mipmaps hoặc filter chưa phù hợp | Mipmap/Aniso/LOD tests |
| Camera quay nhanh thấy texture mờ | Streaming mip chưa cư trú đủ/budget nhỏ | Streaming diagnostics và loading |
| Minimap đen sau resize | Camera.targetTexture trỏ target đã Release | Detach, rebuild, gắn target mới |
| RT memory tăng mỗi lần mở popup | Tạo mới mà không Release/Destroy | Ghi owner/lifecycle, quan sát memory trends |
| GPU memory vẫn cao sau ReleaseTemporary | Pool/driver giữ allocation để tái sử dụng | Không coi đó là leak ngay; đo nhiều vòng |
| Blit effect không chạy trong URP | Dùng `OnRenderImage` của Built-in | Chuyển sang renderer pass đúng version |
| RT MSAA/HDR tốn bất thường | Descriptor kế thừa samples/precision không cần | Frame Debugger, target format/size |
| GPU time tăng, CPU marker thấp | Fill-rate/shader/overdraw | GPU profiling, giảm transparent passes |
| Screenshot làm giật frame | GPU readback/texture upload đồng bộ | Dùng quy trình readback bất đồng bộ khi hỗ trợ |
| Release asset nhưng ảnh còn hiển thị | Shared reference hoặc cache giữ resource | Kiểm tra material/RawImage/Addressables refs |
| Scene reload làm đồ họa mất | Release shared texture/handle quá sớm | Sửa ownership và refcount policy |
| GPU memory thay đổi chậm | Driver/allocator/cache hoặc frame GPU chưa hoàn tất | Lấy mẫu ổn định, so nhiều lần load/unload |

**Thứ tự debug:** xác nhận asset/target nào tồn tại → kiểm tra kích thước/format/mips/samples → xem ai giữ reference → xác định pass có thực sự cần nó → profile CPU/GPU/memory → thử một thay đổi trên Player build.

## 18. Bài thực hành: ngân sách GPU cho minimap và texture 4K

**Bối cảnh:** game Unity 3D có Main Menu, Level01, Level02, một camera minimap, HUD uGUI sử dụng RawImage và 12 texture 4K. Level01 dùng một số prop ở xa và có hai hiệu ứng hậu kỳ. Dự án cần chạy ổn trên desktop và một thiết bị mobile thấp hơn.

### Dữ kiện bài thực hành

| Hạng mục | Dữ kiện |
| --- | --- |
| Texture props | 12 ảnh 4096×4096, xem xét format thực và mipmaps |
| Camera minimap | RT ban đầu 1024×1024, RGBA8, không MSAA |
| Target thử | 1024² → 512² → 256² |
| UI RawImage | Minimap nằm trong một panel có thể tắt |
| Hậu kỳ | Hai pass, phải kiểm tra target tạm dùng đúng pipeline |
| Scene | Main Menu → Level01 → Level02 → Main Menu |
| So sánh | Desktop và mobile Player build |
| Đo | GPU frame time, graphics memory trend, RT count, build size, visual quality |
| Ràng buộc | Không còn RT bị camera/RawImage giữ sai sau khi đóng panel |

### Phần A — Kiểm kê và ước lượng

1. Chọn 12 texture. Ghi source dimension, imported Max Size, **platform format**, mipmaps, Read/Write và kích thước thực khi build.
2. Ước lượng một RGBA32 4096² mip 0 = **64 MiB**; nếu có mip chain đầy đủ xấp xỉ **85,33 MiB**. Nhân với 12 chỉ là **trường hợp giả định cả 12 đều RGBA32 cùng resident**, không phải VRAM thực tế nếu chúng đã được nén hoặc streaming.
3. Tính minimap RGBA8 không mip: 1024² ≈ **4 MiB**; 512² ≈ **1 MiB**; 256² ≈ **0,25 MiB**, chưa tính depth/driver.
4. Dùng profiler kiểm tra phần nào đang chiếm memory thực, thay vì áp số giả định vào bảng benchmark.

### Phần B — Cấu hình và code

5. Tạo `MinimapRenderTargetOwner` với camera chuyên dụng, gán RawImage, khởi đầu ở 1024².
6. Đổi kích thước bằng `Configure` khi chọn quality preset, đảm bảo RT cũ được detach, Release/Destroy và target mới được gán.
7. Đóng/mở minimap 30 lần; theo dõi RT count và graphics memory qua các vòng ổn định.
8. Thử compression/Max Size cho nhóm prop xa; giữ texture nhân vật cận cảnh chất lượng cao.
9. Với 2D HUD icon, thử mipmap on/off và chọn chính sách dựa trên aliasing ở các DPI.
10. Với Built-in, tạo một effect mẫu dùng GetTemporary/ReleaseTemporary. Nếu URP/HDRP, thay bằng pass/Render Graph đúng phiên bản, không dùng `OnRenderImage`.
11. Thử dùng `RuntimeThumbnailOwner` để tạo texture 256² một lần; xác minh khi panel đóng, đối tượng texture thuộc owner được Destroy.

### Phần C — Đo A/B

| Ca | Texture policy | Minimap RT | Graphics memory peak | GPU p95 | Visual QA |
| --- | --- | ---: | ---: | ---: | --- |
| A | Original | 1024² | … | … | … |
| B | Original | 512² | … | … | … |
| C | Original | 256² | … | … | … |
| D | Props giảm Max Size/format | 512² | … | … | … |
| E | Props + streaming policy | 512² | … | … | … |

Các giá trị “…” phải được điền từ **Player build và công cụ đo thực tế**. Không trộn thay đổi compression và RT resolution trong cùng lượt A/B rồi kết luận đâu là nguyên nhân.

### Tiêu chí nghiệm thu

- Ghi được **đơn vị MiB**, platform format, số mip levels và giả định của phép tính.
- Không giữ RT cũ qua nhiều lần Configure hoặc mở/đóng panel.
- Camera.targetTexture và RawImage không trỏ vào target đã bị Destroy.
- Không áp `RenderTexture.GetTemporary` cho tài nguyên phải sống qua nhiều frames.
- Không nhầm RenderTexture của minimap với Texture2D asset được import.
- Mipmaps/streaming không khiến texture quan trọng bị mờ kéo dài khi camera chuyển nhanh.
- Không mất nội dung/shader/material sau khi release Addressables hoặc đổi scene.
- Số liệu GPU frame/memory được lấy trên **thiết bị đích**, có baseline và thời gian ổn định.
- Kết quả giảm memory/bandwidth không làm UI minimap hoặc scene trở nên khó đọc.

## 19. Câu hỏi ôn tập

1. Vì sao file PNG 4K trên đĩa có kích thước khác graphics memory khi chạy?
2. Texture RGBA32 2048² mip 0 chiếm xấp xỉ bao nhiêu MiB?
3. Vì sao chuỗi mipmap hoàn chỉnh của texture vuông tăng storage xấp xỉ 1/3?
4. BC1 và ASTC 8×8 khác nhau thế nào về số bits/pixel lý thuyết?
5. Vì sao không chọn một compression format duy nhất cho mọi nền tảng?
6. Max Size giảm một nửa mỗi chiều thì số pixel giảm theo tỉ lệ nào?
7. Read/Write Enabled tạo khả năng gì và vì sao có thể tăng CPU memory?
8. `Texture2D.Apply(false, true)` làm gì và không làm gì?
9. Streaming mipmaps khác asset tải qua Addressables/CDN ra sao?
10. RenderTexture depth/stencil và MSAA có thể làm GPU storage tăng bằng cách nào?
11. Vì sao giảm render scale từ 1,0 còn 0,75 không đồng nghĩa GPU FPS tăng 43,75%?
12. RenderTexture thường trú và GetTemporary có vòng đời khác nhau thế nào?
13. Tại sao phải clear Camera.targetTexture trước khi hủy target thuộc owner?
14. Vì sao `OnRenderImage` không thể coi là cách viết chung cho URP/HDRP?
15. RTHandle và Render Graph khác tài nguyên new RenderTexture về ownership ra sao?
16. `Resources.UnloadUnusedAssets` có phù hợp để gọi mỗi frame không? Vì sao?
17. Giảm build size có chứng minh graphics memory đã giảm không?
18. Những công cụ nào giúp phân biệt GPU bandwidth/overdraw với leak texture?
19. Cần giữ những biến nào cố định để thử texture compression và minimap RT resolution bằng A/B?

**Kết luận:** Kiểm soát GPU resources trong Unity không chỉ là giảm texture resolution. Cần phân biệt **format import, mipmap residency, CPU-readable copies, render target color/depth/MSAA và ownership/lifetime**. Texture asset, RenderTexture thường trú và buffer tạm có cơ chế tạo/giải phóng khác nhau; Built-in và SRP cũng có API quản lý resource riêng. Hãy tính ngân sách để xác định ứng viên, kiểm chứng bằng Profiler/Frame Debugger/GPU tools và chốt chất lượng trên **Player build của thiết bị đích**.

