# Cấu hình post processing phù hợp phong cách và ngân sách

Một cảnh game có ánh sáng và vật liệu tốt vẫn có thể trông thiếu nhất quán nếu không quản lý màu sắc, vùng sáng, độ tương phản và các hiệu ứng hậu kỳ. Ngược lại, bật đồng thời **Bloom**, **Ambient Occlusion**, **Depth of Field**, **Motion Blur** và nhiều hiệu ứng toàn màn hình có thể khiến trò chơi vừa khó đọc vừa vượt ngân sách GPU, đặc biệt trên thiết bị di động.

Bài thuộc chương **Render pipeline** của module **GAME_UNITY**. Trong quy trình phát triển và phát hành game bằng Unity, post processing là lớp trình bày hình ảnh của scene, camera, material và hiệu ứng; nó **không thay thế** ánh sáng, shader, bố cục hoặc tối ưu tài nguyên. Mục tiêu là lựa chọn hiệu ứng theo phong cách mỹ thuật, triển khai bằng hệ thống phù hợp với render pipeline, sau đó **đo chi phí trên Player của thiết bị đích**.

Sau bài học, bạn có thể:

- Phân biệt cách cấu hình post processing trong **URP**, **HDRP** và **Built-in Render Pipeline**.
- Thiết lập **Global/Local Volume**, **Volume Profile**, **Volume Layer Mask**, priority và weight.
- Chọn tonemapping, color grading, bloom, vignette, ambient occlusion, độ sâu trường ảnh và khử răng cưa theo mục tiêu hình ảnh.
- Xây dựng các mức chất lượng khác nhau mà vẫn giữ bản sắc thị giác.
- Đặt ngân sách frame/GPU, lập phép đo đối chứng và nhận biết chi phí theo độ phân giải.
- Điều khiển hiệu ứng theo trạng thái gameplay bằng C# mà không sửa trực tiếp asset Volume Profile dùng chung.

## 1. Đặt mục tiêu hình ảnh trước khi bật hiệu ứng

**Post processing** là các phép biến đổi hình ảnh sau hoặc trong những giai đoạn kết xuất chính, tùy render pipeline. Nó có thể xử lý độ phơi sáng, tương phản, màu, glow của vùng sáng, hiệu ứng ống kính và khử răng cưa. Không phải mọi hiệu ứng đều chạy trong cùng một pass hay theo một thứ tự cố định ở tất cả phiên bản Unity.

Ví dụ cùng một scene:

| Mục tiêu nghệ thuật | Lựa chọn thường có ích | Rủi ro cần tránh |
| --- | --- | --- |
| **Fantasy rực rỡ** | Tonemapping mềm, Bloom có kiểm soát, màu ấm ở nguồn sáng phép thuật. | Vùng sáng trắng cháy, mất đường viền nhân vật và UI. |
| **Kinh dị ít sáng** | Color grading lạnh, tương phản có chủ đích, vignette nhẹ khi hợp ngữ cảnh. | Đẩy vùng tối thành không nhìn thấy đường đi hoặc vật phẩm. |
| **Stylized/mobile** | Bảng màu rõ, tonemapping và color adjustments nhẹ, AA phù hợp. | Nhiều full-screen effects làm mờ nét cel-shading và tăng fill-rate. |
| **Thi đấu/đọc thông tin nhanh** | Màu phân biệt đội, silhouette rõ, AA không quá nhòe. | Motion Blur, DOF hoặc Bloom che mục tiêu và giao diện. |

**Phong cách không đồng nghĩa số lượng hiệu ứng.** Một game có thể đạt hình ảnh mạnh nhờ palette, ánh sáng và material; post processing chỉ điều chỉnh có chọn lọc. Việc thay đổi màu phải được kiểm tra ở cả giao diện, dấu hiệu nguy hiểm, đối tượng tương tác và các tùy chọn hỗ trợ thị giác.

### Chốt ba tiêu chí trước khi cấu hình

1. **Art direction:** ba đến năm ảnh tham chiếu, vùng màu chủ đạo, độ sáng môi trường và độ nổi của nhân vật.
2. **Thiết bị đích:** PC/console hay mobile, độ phân giải nội bộ, FPS mục tiêu và thời lượng pin/nhiệt độ.
3. **Khả năng đọc gameplay:** enemy và đường đi có nhận ra được khi có cháy nổ, thời tiết, camera chuyển động hoặc HUD không?

## 2. Pipeline quyết định bộ công cụ

| Render pipeline | Cấu hình tổng quan | Lưu ý |
| --- | --- | --- |
| **Universal Render Pipeline (URP)** | Dùng **Volume Profile** và các override post processing; cấu hình camera/URP Asset/Renderer theo phiên bản. | Phù hợp nhiều nền tảng, nhưng hiệu ứng hỗ trợ và chi phí thay đổi theo URP version, renderer và thiết bị. |
| **High Definition Render Pipeline (HDRP)** | Dùng **Volume Framework** với các hiệu ứng, exposure và hệ ánh sáng được thiết kế cho đồ họa cao cấp. | Nhiều lựa chọn nâng cao nhưng đòi hỏi GPU/bộ nhớ và cấu hình chất lượng thích hợp. |
| **Built-in Render Pipeline** | Với các dự án cũ, có thể dùng **Post Processing Stack v2** hoặc hiệu ứng image effect riêng. | Không dùng lẫn hướng dẫn Volume của URP/HDRP một cách máy móc; hệ cài đặt và API khác. |

**Kiểm tra pipeline trước khi làm theo tutorial:** xem Graphics/Quality settings và Render Pipeline Asset đang hoạt động. Một dự án có thể sử dụng asset/chất lượng khác nhau cho các quality level. Nếu đang ở Built-in, package `UnityEngine.Rendering.Universal` không tự có sẵn; nếu ở HDRP, đừng tìm đúng những menu và checkbox riêng của URP.

Trong phần thực hành và ví dụ C#, bài sử dụng **Volume Framework của SRP**, áp dụng chủ yếu với **URP hoặc HDRP**. Tên vị trí các mục Inspector có thể khác giữa phiên bản; hãy dựa vào mô tả chức năng thay vì sao chép một đường dẫn menu duy nhất.

## 3. Hiểu quy trình màu: HDR, exposure, tonemapping và grading

Một mô hình tư duy đơn giản:

```text
Scene lighting + materials
        ↓
Giá trị màu/độ sáng trong quá trình render (có thể HDR)
        ↓
Exposure / tonemapping / color grading
        ↓
Các hiệu ứng screen-space và khử răng cưa
        ↓
Hình ảnh cuối cùng + UI/compositing theo pipeline
```

Sơ đồ mang tính **khái niệm**, không phải thứ tự pass bắt buộc. Bloom extraction, TAA, temporal history và compositing của URP/HDRP có thể nằm ở các giai đoạn khác nhau. Đừng dựa vào sơ đồ này để đoán pass thật: dùng Frame Debugger hoặc GPU capture.

**HDR rendering** cho phép các giá trị sáng vượt dải hiển thị thông thường trong các giai đoạn render phù hợp; **tonemapping** ánh xạ dải sáng lớn đó về hình ảnh có thể trình bày. Nếu tắt HDR hoặc pipeline/device giới hạn HDR, cách Bloom và tonemapping phản ứng có thể thay đổi.

- **Exposure:** kiểm soát mức phơi sáng. Thay đổi exposure quá nhanh khiến người chơi khó định hướng.
- **Tonemapping:** điều chỉnh cách vùng sáng và màu mạnh được nén vào dải hiển thị. Lựa chọn ACES hoặc Neutral (nếu pipeline hỗ trợ) tạo cảm giác khác nhau; không có preset nào phù hợp mọi game.
- **White balance:** thay đổi cảm nhận nóng/lạnh của màu.
- **Color adjustments/Color grading:** điều chỉnh contrast, saturation, hue, shadows/highlights; dùng để thống nhất phong cách, không để cứu một hệ ánh sáng bị cấu hình sai.
- **LUT (Look-Up Table):** cách tái tạo một phép biến đổi màu đã được thiết kế; phải tương thích workflow, color space và pipeline hiện tại.

**Ví dụ:** một game khám phá dùng material rõ màu, ánh nắng chiều vàng và bầu trời xanh. Trước khi tăng saturation toàn cảnh, hãy chọn màu ánh sáng chính/phụ và kiểm tra nhân vật có còn tách khỏi nền hay không; tăng saturation có thể làm cả vùng nguy hiểm và vùng trang trí đều nổi bật như nhau.

### Color space và kiểm chứng trên màn hình

Kiểm tra dự án dùng **Linear** hay **Gamma color space** theo khả năng nền tảng và render pipeline. Không đổi color space chỉ để một screenshot trông đẹp hơn; việc đổi ảnh hưởng cách lighting, texture sRGB và shader cho ra kết quả. Đối chiếu trên thiết bị đích với cài đặt độ sáng và khả năng HDR/SDR thực tế. Một bộ tham số đẹp trên màn hình phát triển không bảo đảm dễ đọc trên điện thoại ngoài trời.

## 4. Global Volume và Local Volume: phối hợp mà không sửa scene liên tục

Trong URP/HDRP, **Volume** chứa một **Volume Profile** gồm các override. Một cấu hình hay dùng:

```text
Level (scene)
├── GlobalLookVolume
│   └── Profile: Tonemapping + ColorAdjustments
├── CaveLookVolume
│   ├── Collider: BoxCollider (Is Trigger)
│   └── Profile: ColorAdjustments + Vignette
├── DangerMoodVolume
│   └── Profile: Vignette + ColorAdjustments
├── MainCamera
└── Player
```

| Khái niệm | Tác dụng | Ví dụ |
| --- | --- | --- |
| **Global Volume** | Có ảnh hưởng toàn vùng có volume tham gia, không cần vào collider cụ thể. | Bảng màu nền cho level. |
| **Local Volume** | Chỉ ảnh hưởng khi Volume Trigger đi vào vùng ảnh hưởng dựa trên Collider và khoảng blend. | Hang động tối hơn ngoài trời. |
| **Priority** | Quyết định thứ tự/ưu tiên pha trộn của các Volume có liên quan. | Volume nguy hiểm ghi đè một phần không khí chung. |
| **Weight (0–1)** | Điều khiển mức đóng góp của Volume. | Fade hiệu ứng “HP thấp” từ 0 đến 0,8. |
| **Blend Distance** | Khoảng chuyển tiếp khi đến gần ranh giới Local Volume. | Không đổi màu đột ngột khi qua cửa hang. |
| **Volume Layer Mask** | Camera chỉ xét Volume trên các layer được cấu hình. | Camera gameplay nhận môi trường, UI camera không nhận hiệu ứng thế giới. |
| **Override checkbox** | Xác định thuộc tính nào của effect thực sự được Volume tác động. | Mood Volume chỉ đổi Saturation và Vignette, không chạm Exposure. |

**Phần dễ nhầm:** thêm một component effect vào Profile nhưng chưa bật **override** cho thuộc tính cần điều chỉnh có thể khiến Volume không thay đổi kết quả như mong muốn. Ngược lại, bật override quá nhiều ở Volume ưu tiên cao có thể vô tình ghi đè thông số của vùng khác.

### Quy trình thiết lập URP

1. Xác minh project dùng **URP Asset** đúng với quality level cần đo, cùng Renderer đang hoạt động.
2. Tạo `GlobalLookVolume`, thêm component **Volume**, chọn **Global** và tạo/gán Profile.
3. Trong Profile, thêm override như **Tonemapping**, **Color Adjustments** và, nếu cần, **Bloom**. Chỉ bật thuộc tính thực sự muốn điều chỉnh.
4. Trên camera gameplay, xác minh **post processing được cho phép** và **Volume Layer Mask** bao gồm layer của các Volume. Vị trí cài đặt có thể khác theo version/Renderer.
5. Tạo `CaveLookVolume` dạng Local; thêm Collider thể hiện vùng tác động, cấu hình **Blend Distance** và priority; di chuyển camera qua ranh giới để kiểm tra.
6. Tắt/bật từng Volume và effect để xác định ảnh hưởng thật, tránh tin rằng chỉ cần cấu hình Inspector là hiệu ứng đã hoạt động.

Ở một số phiên bản URP, cần kiểm tra thêm **HDR**, yêu cầu **Depth Texture** hoặc các tính năng Renderer/feature riêng cho screen-space effects. Ví dụ SSAO thường được tổ chức qua **Renderer Feature**/thiết lập URP phù hợp chứ không nhất thiết là một nút Volume giống Bloom. Đừng coi mọi hiệu ứng của HDRP đều có một mục tương ứng trong URP.

### HDRP và Built-in

HDRP cũng dùng Volume, nhưng có cách cấu hình exposure, tone mapping và những hiệu ứng nâng cao riêng. Hãy dùng Profile của HDRP, cấu hình frame settings/camera và chất lượng theo yêu cầu dự án. Với Built-in cũ, Post Processing Stack v2 thường dùng **Post-process Layer** trên camera và **Post-process Volume**; quy tắc tham chiếu và stack khác SRP Volume. **Không ghép hai hệ quản lý post processing vào một scene** rồi xem chúng là cùng một pipeline.

## 5. Chọn hiệu ứng theo lợi ích, lỗi hình ảnh và chi phí

| Hiệu ứng | Giá trị thị giác/gameplay | Rủi ro hoặc chi phí cần đo |
| --- | --- | --- |
| **Tonemapping** | Giữ chuyển tiếp vùng sáng mềm, thống nhất màu. | Thay đổi cảm giác material và saturation; cần kiểm tra HDR/SDR. |
| **Color Grading** | Thể hiện thời tiết, vùng nguy hiểm, phong cách. | Mất chi tiết vùng tối, sai màu nhận diện đội hoặc vật thể tương tác. |
| **Bloom** | Cảm giác phát sáng của phép thuật, đèn, neon. | Nhiều pass lọc/blur, bandwidth và glow tràn; làm nhòe chi tiết/biển báo. |
| **Vignette** | Tập trung chú ý, căng thẳng khi HP thấp. | Làm tối góc, che thông tin gần mép màn hình. |
| **Depth of Field (DOF)** | Tách chủ thể trong cutscene, đối thoại. | Blur nhiều pixel, khó nhìn HUD/mục tiêu; phụ thuộc depth và có thể khá tốn GPU. |
| **Motion Blur** | Cảm giác vận tốc trong cinematic/đua xe. | Nhòe khi xoay camera, giảm khả năng quan sát, cần motion/depth data thích hợp. |
| **Ambient Occlusion (AO/SSAO)** | Tăng cảm giác tiếp xúc giữa vật thể/bề mặt. | Screen-space cost, halo hoặc tối sai ở cạnh; không thay thế GI/baked lighting. |
| **Film Grain / Chromatic Aberration** | Chất phim hoặc hiệu ứng trạng thái đặc biệt. | Tăng nhiễu, giảm độ rõ chữ và mục tiêu; dễ bị lạm dụng. |
| **Anti-aliasing (FXAA/SMAA/TAA...)** | Giảm răng cưa cạnh và shimmer. | Một số phương án làm mềm ảnh hoặc có ghosting; TAA cần lịch sử frame và xử lý motion. |

**Không có một bảng “ms cố định” đúng cho mọi GPU.** Giá một effect phụ thuộc resolution, thuật toán được dùng, shader, số sample/pass, HDR format, bộ nhớ băng thông, render scale và GPU cụ thể. Trên GPU mobile giới hạn bandwidth, một pass đơn giản đọc/ghi toàn màn hình cũng có thể đáng kể.

### Hiệu ứng dễ làm sai bản sắc thị giác

- **Cel-shading/toon:** Bloom mạnh hoặc TAA quá mềm có thể làm mất đường viền sắc. Ưu tiên màu/ánh sáng rõ và AA phù hợp.
- **Pixel art/low-resolution:** DOF và blur hậu kỳ có thể phá tính sắc nét có chủ đích; cân nhắc scaling/filtering trước.
- **Game hành động nhanh:** Motion Blur và DOF mạnh có thể che kẻ địch/đạn. Cần lựa chọn tắt hoặc giảm.
- **Kinh dị:** tối màu có chủ ý vẫn phải cho phép nhận biết đường đi, vật phẩm quan trọng và phụ đề.

## 6. Khử răng cưa và độ phân giải: không thể quyết định tách rời

Hiệu ứng hậu kỳ thường làm việc trên buffer theo **độ phân giải nội bộ**. Nếu render scale giảm, cả độ sắc nét và chi phí một số pass có thể thay đổi.

Ví dụ số pixel:

```text
1920 × 1080 = 2.073.600 pixel
2560 × 1440 = 3.686.400 pixel

3.686.400 / 2.073.600 ≈ 1,78 lần pixel
```

Một full-screen pass theo pixel ở 1440p có thể xử lý nhiều dữ liệu hơn 1080p, nhưng **thời gian thực không nhất thiết tăng đúng 1,78 lần** vì cache, bandwidth, số sample, dynamic resolution và phần chi phí cố định.

### Quy tắc lựa chọn khử răng cưa

| Phương án | Khi cân nhắc | Vấn đề cần kiểm tra |
| --- | --- | --- |
| **FXAA** | Cần giải pháp hậu kỳ tương đối đơn giản cho cạnh răng cưa. | Có thể làm mềm texture và chữ nếu áp lên cả UI. |
| **SMAA** | Ưu tiên giữ cạnh rõ hơn trong một số cảnh; chỉ khi pipeline hỗ trợ. | Chất lượng còn phụ thuộc thuật toán/cài đặt cụ thể. |
| **TAA** | Muốn giảm shimmer theo thời gian, đặc biệt với hình học mảnh và camera chuyển động. | Ghosting, blur, lịch sử khung hình, chuyển camera/teleport và tương thích với pipeline. |
| **MSAA** | Khử răng cưa tại rasterization, hữu ích ở một số cấu hình forward. | Tốn băng thông/bộ nhớ và không giải quyết mọi aliasing từ shader; tương thích phụ thuộc renderer. |

MSAA không đơn giản là “một post-processing effect” giống Bloom; nó hoạt động ở giai đoạn render khác. URP/HDRP có các tổ hợp và giới hạn riêng, đặc biệt khi dùng deferred rendering, TAA hay upscaler. **Không tự giả định bật được mọi loại AA cùng lúc** hoặc tất cả cộng chất lượng mà không tăng chi phí.

**Camera stacking/UI:** nếu game dùng camera world và overlay camera/UI, phải xác định ở camera nào post processing chạy và UI được composite ở giai đoạn nào. Mục tiêu thường là **UI vẫn sắc nét và đọc được** dù thế giới có DOF/Bloom. Kiểm chứng bằng ảnh chụp Frame Debugger và Player, không chỉ dựa vào hierarchy camera.

## 7. Ngân sách thời gian khung hình và GPU

Mục tiêu FPS cho phép ước lượng **thời gian mỗi frame**:

| FPS mục tiêu | Thời gian frame lý tưởng |
| --- | --- |
| **30 FPS** | 1.000 / 30 ≈ **33,33 ms** |
| **60 FPS** | 1.000 / 60 ≈ **16,67 ms** |
| **120 FPS** | 1.000 / 120 ≈ **8,33 ms** |

Đây là **tổng ngân sách khung hình**, không phải số ms dành riêng cho post processing. CPU simulation, rendering preparation, GPU passes, present/VSync, bộ nhớ và các giới hạn khác cùng ảnh hưởng FPS. CPU và GPU có thể chạy chồng thời gian nên **không đơn giản cộng mọi số CPU/GPU** từ Profiler để suy ra tổng frame time.

### Cách lập ngân sách thực tế

1. Đo **baseline GPU frame time** khi tắt các hiệu ứng chưa cần.
2. Xác định **mức tăng cho phép** và khoảng **headroom** để chịu cảnh nhiều đèn, particle, UI hoặc nhiệt độ thiết bị tăng.
3. Bật **một hiệu ứng mỗi lần**, đo ở đúng camera, độ phân giải, scene và tuyến di chuyển.
4. Chốt **set hiệu ứng tối thiểu** đạt yêu cầu nghệ thuật, rồi tạo các level chất lượng.
5. Kiểm tra lại **frame time percentile, hiện tượng giật và bộ nhớ**, không chỉ nhìn FPS trung bình.

**Ví dụ giả định để luyện tính**, không phải kết quả đo Unity chung:

```text
Mục tiêu:               60 FPS → 16,67 ms/frame
Baseline GPU:           11,50 ms
Headroom muốn giữ:       2,00 ms

Ngân sách tăng cho post FX:
16,67 - 11,50 - 2,00 = 3,17 ms
```

Với số liệu giả định sau:

| Hiệu ứng thử riêng lẻ | Chi phí GPU tăng giả định |
| --- | ---: |
| Tonemapping/Color Adjustments | +0,25 ms |
| Bloom | +0,80 ms |
| AO | +1,30 ms |
| DOF | +2,50 ms |
| Motion Blur | +1,10 ms |

Nếu **tạm giả định** chi phí cộng tuyến tính để tính nháp, bộ **Tonemapping + Bloom + AO** tăng `0,25 + 0,80 + 1,30 = 2,35 ms`, tạo GPU frame khoảng `13,85 ms` và còn `16,67 - 13,85 = 2,82 ms`. Thêm DOF sẽ đưa tổng nháp lên `16,35 ms`, chỉ còn `0,32 ms`, **không đạt** mục tiêu giữ headroom 2 ms.

**Lưu ý:** hiệu ứng thực tế có thể **không cộng tuyến tính** do shared intermediate buffers, thay đổi pass, render scale hoặc tối ưu của GPU. Phép tính này chỉ giúp ưu tiên lựa chọn; quyết định cuối dựa trên đo **toàn bộ cấu hình cùng lúc**.

## 8. Ví dụ C#: blend “trạng thái nguy hiểm” bằng Volume.weight

Một cách giữ bản sắc hình ảnh là sử dụng:

- `GlobalLookVolume`: baseline màu/tonemapping cho toàn level.
- `DangerMoodVolume`: Global Volume ưu tiên cao hơn, chỉ override **Vignette** và một chút **Saturation**; mặc định `Weight = 0`.
- Một component đọc trạng thái gameplay (ví dụ HP thấp) rồi **thay trọng số Volume**, thay vì trực tiếp chỉnh từng giá trị trên shared Profile asset.

Tạo file **`PostFxMoodController.cs`**, dùng với **URP/HDRP Volume Framework**:

```csharp
using UnityEngine;
using UnityEngine.Rendering;

public sealed class PostFxMoodController : MonoBehaviour
{
    [SerializeField] private Volume dangerMoodVolume;
    [SerializeField, Range(0f, 1f)]
    private float dangerWeight = 0.75f;
    [SerializeField, Min(0f)]
    private float blendSeconds = 0.4f;
    [SerializeField]
    private bool useUnscaledTime = true;

    private bool dangerActive;

    private void OnEnable()
    {
        if (dangerMoodVolume != null)
            dangerMoodVolume.weight = 0f;
    }

    public void SetDangerActive(bool value)
    {
        dangerActive = value;
    }

    [ContextMenu("Danger On")]
    private void DebugDangerOn()
    {
        SetDangerActive(true);
    }

    [ContextMenu("Danger Off")]
    private void DebugDangerOff()
    {
        SetDangerActive(false);
    }

    private void Update()
    {
        if (dangerMoodVolume == null)
            return;

        float targetWeight = dangerActive
            ? dangerWeight : 0f;

        float dt = useUnscaledTime
            ? Time.unscaledDeltaTime
            : Time.deltaTime;

        // blendSeconds là thời gian cho toàn khoảng trọng số 0→1.
        float maxStep = blendSeconds > 0f
            ? dt / blendSeconds
            : 1f;

        dangerMoodVolume.weight = Mathf.MoveTowards(
            dangerMoodVolume.weight,
            targetWeight,
            maxStep);
    }

    private void OnDisable()
    {
        if (dangerMoodVolume != null)
            dangerMoodVolume.weight = 0f;

        dangerActive = false;
    }
}
```

### Cách dùng

1. Tạo `DangerMoodVolume` với **Is Global = true**, layer nằm trong Volume Layer Mask của gameplay camera và priority cao hơn `GlobalLookVolume`.
2. Tạo Profile chỉ có những thuộc tính cần pha thêm (ví dụ Vignette intensity vừa phải và saturation giảm nhẹ). Đừng bật override Exposure/Bloom nếu chúng không phải một phần của trạng thái nguy hiểm.
3. Đặt `Weight = 0` trong Inspector, gán Volume vào script `PostFxMoodController` trên một GameObject luôn active khi chơi.
4. Trong Play Mode, dùng hai lệnh **Danger On** / **Danger Off** trong menu ngữ cảnh của component. Quan sát hiệu ứng chuyển dần thay vì đổi đột ngột.
5. Khi tích hợp Health/Gameplay State, chỉ gọi `SetDangerActive(healthRatio < 0.25f)` tại nơi sở hữu logic trạng thái hoặc từ một subscriber; không bắt `HealthState` tự truy tìm Camera/Volume.

Code chỉ thay **`Volume.weight` của instance trong scene**; không sửa `VolumeProfile.sharedProfile` nên tránh đổi tài nguyên cấu hình dùng chung ngoài ý muốn. Nếu cùng Volume còn bị Timeline hoặc script khác điều khiển, phải xác định **một nơi sở hữu giá trị weight** hoặc có coordinator pha trộn các yêu cầu.

**Time policy:** `unscaledDeltaTime` cho phép hiệu ứng trở về bình thường ngay cả khi game pause; nếu muốn mọi thay đổi hình ảnh dừng theo gameplay, đặt `useUnscaledTime = false`. Cần xác định hành vi UI Pause và camera cinematic riêng, không mặc định mọi Volume phải tiếp tục blend khi `timeScale = 0`.

## 9. Phân tầng chất lượng: giữ art direction, giảm chi phí đắt

Mục tiêu của các preset **Low/Medium/High** không phải là tắt ngẫu nhiên nhiều hiệu ứng, mà là giữ những thành phần tạo phong cách với chi phí thấp nhất.

| Thiết lập minh họa | Low (mobile yếu) | Medium | High (GPU mạnh) |
| --- | --- | --- | --- |
| Tonemapping + palette | Giữ nếu được hỗ trợ và hợp art direction. | Giữ. | Giữ. |
| Bloom | Tắt hoặc chất lượng thấp/radius nhỏ. | Bật tiết chế. | Bật nếu có chủ đích. |
| AO | Tắt, hoặc chuyển sang baked/material cues. | Quality thấp sau khi đo. | Bật khi lợi ích rõ và chi phí đạt. |
| DOF | Tắt trong gameplay. | Chỉ cutscene/tình huống đặc biệt. | Dùng có chọn lọc, tránh mờ HUD. |
| Motion Blur | Thường tắt. | Có tùy chọn bật cho cinematic. | Có tùy chọn bật, mặc định theo thiết kế. |
| Film Grain / Chromatic Aberration | Thường tắt. | Rất nhẹ nếu cần. | Chỉ khi bổ sung rõ phong cách. |
| AA | Chọn phương án phù hợp renderer và độ phân giải. | Tăng chất lượng theo kiểm thử. | Cân nhắc temporal và ghosting. |
| Render Scale / resolution | Có thể thấp hơn, nhưng phải giữ chữ và silhouette rõ. | Cân đối. | Ưu tiên độ rõ và frame budget. |

**Đây là cấu hình gợi ý, không phải preset bắt buộc.** Một game pixel art có thể không dùng tonemapping theo cách của một game HDR; một tựa game mobile mới có thể hỗ trợ nhiều hiệu ứng hơn desktop cũ. Chọn dựa trên GPU, scene và chất lượng thực tế.

Trong Unity, Quality Settings và pipeline assets/renderer settings có thể thay đổi giữa các quality level. Hãy đảm bảo **đúng chất lượng được gán cho thiết bị** khi đo, kiểm tra camera hiện đang chạy pipeline asset nào, và thử lại khi đổi quality ở runtime. Nếu làm chức năng “Post Processing: Off”, xác định rõ **color management/tonemapping bắt buộc** có cần giữ hay không; tắt toàn bộ có thể đổi look rất mạnh, không chỉ tăng FPS.

### Không nên bỏ qua chi phí bộ nhớ

Hiệu ứng toàn màn hình có thể cần intermediate render textures, depth/normal/motion buffers hoặc temporal history. Cùng một setting có thể tiêu tốn **bộ nhớ và băng thông** khác nhau theo độ phân giải/HDR format. Với thiết bị mobile, giảm render scale có thể giúp một số chi phí nhưng cũng làm hình mờ hơn; xét đồng thời GPU time, memory và chất lượng ảnh.

## 10. Quy trình đo có thể tái hiện

Một phép đánh giá post processing nên có **cảnh đối chứng và dữ liệu**:

| Bước | Việc làm | Cần lưu lại |
| --- | --- | --- |
| 1 | Chọn build target, quality, resolution/render scale, scene và camera cụ thể. | Phiên bản Unity/pipeline, thiết bị, FPS target. |
| 2 | Chốt đường chạy/camera path và tình huống nhiều đèn, particle, enemy. | Điều kiện test lặp lại được. |
| 3 | Chạy Player baseline, không bật những effect đang xem xét. | GPU frame time, CPU frame time, memory, chất lượng hình ảnh. |
| 4 | Bật từng effect, giữ các yếu tố khác không đổi. | Mức chênh lệch GPU và lỗi hình ảnh. |
| 5 | Bật **tổ hợp cuối** theo art direction. | Chi phí tổ hợp thật, thay vì chỉ cộng số từng effect. |
| 6 | Thử các đoạn nhiều chuyển động hoặc ánh sáng thay đổi. | Ghosting, exposure pumping, flicker, stutter. |
| 7 | Thử từng quality level và thiết bị đích. | Có giữ tính dễ đọc và headroom không? |

### Công cụ thích hợp

- **Unity Profiler:** so sánh CPU/GPU frame time khi thiết bị hỗ trợ GPU profiling. Quan sát biến thiên frame time, không chỉ Average FPS.
- **Frame Debugger:** nhìn các draw/pass và render target; hữu ích để biết effect thật sự thêm bước nào vào pipeline. Đây không phải công cụ đo GPU ms chính xác.
- **RenderDoc hoặc GPU capture của nền tảng:** điều tra bandwidth, pass, render texture và các phần tốn GPU khi có hỗ trợ.
- **Memory Profiler:** kiểm tra memory khi tạo/tắt camera, đổi resolution, load scene và sử dụng history buffers.
- **Ảnh chụp so sánh cùng camera:** đối chiếu vùng highlight, shadow detail, particle, UI/đường viền nhân vật.

**Đừng kết luận từ Editor Scene View.** Editor có overhead và chế độ hiển thị khác Player. Một số hiệu ứng/gpu timing khác theo backend đồ họa, API, HDR swapchain và driver. Phải thử **Development Build hoặc Player tương ứng** trên thiết bị đích; khi tối ưu cuối cùng nên kiểm tra cấu hình phát hành đại diện.

### Chọn chỉ số đúng

Không chỉ đo một frame đẹp. Ghi cả khung hình nhiều nhân vật, hiệu ứng cháy nổ, tối/ngoài trời và chuyển camera. Với mobile, hãy thử đủ thời gian để biết thiết bị có **giảm xung do nhiệt** hay không. Tách GPU-bound và CPU-bound: nếu GPU còn rảnh nhưng game kẹt main thread, giảm Bloom có thể ít làm tăng FPS dù GPU ms đã giảm.

## 11. Bài thực hành: lựa chọn hiệu ứng cho game hành động 60 FPS

**Bối cảnh:** một scene 3D có nhân vật, enemy, tường, đèn neon và phép thuật. Game dùng **URP**, mục tiêu **60 FPS ở 1920×1080** trên một PC mục tiêu. Đây là **tình huống luyện tập** với chi phí GPU giả định để xây nguyên tắc; sau đó bạn thay số bằng kết quả từ thiết bị thật.

### Phần A — cấu hình

1. Tạo `PostFxBudgetLab` với một camera gameplay, vài material phát sáng và một HUD thanh HP dễ nhìn. Xác minh URP Asset/Renderer của quality level.
2. Tạo `GlobalLookVolume` với Tonemapping/Color Adjustments. Chỉnh màu sao cho enemy rõ trên nền, vùng sáng không che đường đi.
3. Thêm Bloom nhẹ để neon nổi bật, xem vùng sáng trên cả enemy, vật thể tương tác và HUD.
4. Tạo `DangerMoodVolume` với Vignette và giảm saturation vừa phải; gắn `PostFxMoodController` để thử bật/tắt và kiểm tra thời gian blend.
5. Thử AO nếu pipeline/renderer hỗ trợ, rồi thử DOF riêng trong một camera cinematic (không làm mờ gameplay mặc định). Với mỗi hiệu ứng, lưu ảnh đối chứng và điều kiện test.
6. Bật lần lượt những AA mode được URP version/renderer hỗ trợ, kiểm tra độ rõ silhouette, shimmer và UI trong lúc camera lia nhanh.

### Phần B — bài toán ngân sách

Cho các dữ liệu **giả định độc lập để tính nháp**:

| Thành phần | GPU time |
| --- | ---: |
| Baseline không có những post FX cần lựa chọn | 11,50 ms |
| Tonemapping/Color Adjustments | +0,25 ms |
| Bloom | +0,80 ms |
| AO | +1,30 ms |
| DOF | +2,50 ms |
| Motion Blur | +1,10 ms |

**Yêu cầu:** chọn một bộ hiệu ứng trong ngân sách 16,67 ms/frame và **chừa tối thiểu 2 ms headroom**. Ưu tiên giữ màu sắc và neon, còn DOF chỉ dành cho cutscene nếu đủ ngân sách.

**Tự đối chiếu sau khi tính:**

- Giới hạn dành cho các effect thêm vào: `16,67 − 11,50 − 2,00 = 3,17 ms`.
- Tonemapping + Bloom + AO: `0,25 + 0,80 + 1,30 = 2,35 ms`, tổng GPU nháp `13,85 ms`; headroom còn `2,82 ms`.
- Nếu thêm DOF: chi phí nháp tăng lên `4,85 ms`, tổng `16,35 ms`; headroom chỉ `0,32 ms`, không đạt yêu cầu dự phòng.
- Tonemapping + Bloom không AO: tăng `1,05 ms`; tổng `12,55 ms`, headroom `4,12 ms`, có thể phù hợp Low/Medium nếu môi trường không thật sự cần AO.

Đây là **phép tính ngân sách sơ bộ**, không phải benchmark. Đo toàn bộ tổ hợp trên GPU thật để xác định các pass có chia sẻ chi phí hay không.

### Phần C — kiểm thử trên Player

Thực hiện ba lượt độc lập, **giữ cố định build/resolution/camera path**:

| Lượt | Cấu hình | Điều cần ghi |
| --- | --- | --- |
| **Low** | Tonemapping + grading cơ bản, Bloom tắt hoặc giảm; AO/DOF/Motion Blur tắt. | GPU time, độ rõ enemy và vùng sáng. |
| **Medium** | Tonemapping + Bloom nhẹ, AO nếu được đo là có lợi; không DOF gameplay. | Có đạt 60 FPS và còn headroom không? |
| **High** | Tổ hợp được art team phê duyệt, có hiệu ứng nâng cao theo ngân sách. | GPU frame time ở cảnh nặng, visual artifacts và memory. |

Kết thúc thực hành, viết **một quyết định kỹ thuật**: hiệu ứng nào bắt buộc vì phong cách, hiệu ứng nào có thể tắt theo thiết bị, và số đo nào chứng minh lựa chọn. Không chỉ nêu “bật tất cả vì nhìn đẹp”.

## 12. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân có thể xảy ra | Hướng kiểm tra |
| --- | --- | --- |
| Thêm Volume nhưng hình không đổi | Camera chưa bật post processing; Volume Layer Mask không khớp; override chưa bật hoặc weight = 0. | Kiểm tra camera, layer, priority/weight và Profile. |
| Vùng hang đổi màu đột ngột | Local Volume thiếu Blend Distance hoặc collider/vị trí trigger không phù hợp. | Kiểm tra vùng và độ chuyển tiếp. |
| Material neon không glow | Bloom chưa bật/threshold chưa phù hợp; HDR hoặc camera/pipeline không cấu hình như dự kiến. | Kiểm tra giá trị phát sáng, Bloom và HDR theo phiên bản. |
| Hình quá vàng/tối hoặc mất chi tiết | Exposure/tonemapping/grading nhiều lớp chồng không có art direction. | Tắt từng override, so ảnh cùng camera. |
| Ảnh nhòe khi lia camera | TAA ghosting, Motion Blur, DOF hoặc upscaling. | Tắt từng hiệu ứng để xác định nguồn; thử AA khác. |
| UI bị blur/bloom | UI được composite trước các pass ảnh hưởng camera cuối hoặc setup camera stacking chưa đúng. | Kiểm tra render order, overlay camera và Frame Debugger. |
| FPS giảm mạnh khi tăng độ phân giải | Full-screen pass/bandwidth tăng theo pixel; GPU fill-rate hạn chế. | Đo GPU time, render scale và số pass. |
| Bật AO mà nhân vật có viền đen | Screen-space AO halo, bias/radius/normal-depth setup không phù hợp. | Giảm radius/quality, kiểm tra depth/normal và renderer feature. |
| Bloom đẹp ở Editor nhưng quá mạnh trên máy khác | Color space, HDR/SDR, màn hình hoặc pipeline quality khác. | So sánh Player trên thiết bị đích với cài đặt xác định. |
| Chuyển quality mà hình đổi không như dự kiến | Pipeline asset/camera override/renderer khác giữa các level. | Kiểm tra quality và pipeline đang hoạt động. |
| Tắt Bloom mà GPU time không giảm rõ | CPU-bound hoặc effect không chạy trên camera đang đo. | Dùng GPU Profiler/Frame Debugger, cô lập camera. |

## 13. Tự kiểm tra

1. Vì sao không nên bật mọi post-processing effect chỉ vì GPU trên máy phát triển còn dư?
2. Trong URP/HDRP, **Global Volume** và **Local Volume** khác nhau ở điểm nào?
3. `Volume.weight` và `priority` giải quyết hai vấn đề gì khác nhau?
4. Tại sao cần kiểm tra **Volume Layer Mask** và override checkbox khi effect không xuất hiện?
5. Bloom có thay thế đèn, emission và material hợp lý không?
6. Vì sao DOF và Motion Blur có thể không phù hợp với gameplay đối kháng tốc độ cao?
7. 60 FPS tương ứng khoảng bao nhiêu ms/frame, và tại sao đó không phải toàn bộ ngân sách post processing?
8. Nếu cấu hình chạy chậm ở 1440p hơn 1080p, có thể kết luận mỗi effect chậm đúng 1,78 lần không?
9. Vì sao `Volume.profile` dùng chung trong asset cần được phân biệt với điều chỉnh `Volume.weight` trên instance scene?
10. Tại sao phải đo trên Player của thiết bị đích thay vì chỉ xem FPS trong Editor?

**Gợi ý đối chiếu:**

1. Art direction và khả năng đọc gameplay quan trọng; hiệu năng có thể khác nhiều trên thiết bị đích.
2. Global ảnh hưởng toàn vùng tham gia; Local pha theo không gian và collider/Blend Distance.
3. Weight điều chỉnh **mức đóng góp**, priority ảnh hưởng **thứ tự ưu tiên/pha trộn** của các Volume.
4. Camera có thể không xét Volume hoặc Profile chưa thực sự override thuộc tính cần đổi.
5. **Không.** Bloom nhấn mạnh vùng sáng đã được tạo bởi nội dung render phù hợp.
6. Chúng làm mờ đối tượng, dấu hiệu nguy hiểm và khả năng quan sát trong lúc chuyển động nhanh.
7. Khoảng **16,67 ms** cho toàn khung hình; còn cần các phần CPU/GPU khác và khoảng dự phòng.
8. **Không.** Pixel count tăng khoảng 1,78 lần nhưng GPU cost còn tùy pass, format và bottleneck.
9. Sửa shared Profile có thể ảnh hưởng những Volume dùng chung; thay weight scene instance chỉ pha mức tác động của Profile đó ở runtime.
10. Editor và Player có overhead, backend, màn hình và ngân sách GPU khác; cần test trường hợp sử dụng thực.

**Ghi nhớ:** post processing là công cụ phục vụ **phong cách và khả năng quan sát**, không phải danh sách hiệu ứng phải bật đủ. Hãy chọn pipeline và Volume đúng, dùng grading/tonemapping làm nền, thêm Bloom/AA/DOF/AO khi có lợi ích cụ thể, rồi **đo chi phí thực của tổ hợp** tại resolution, camera và thiết bị đích trước khi phát hành trò chơi Unity.
