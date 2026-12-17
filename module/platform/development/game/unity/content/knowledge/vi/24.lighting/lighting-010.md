# Kiểm tra ánh sáng trên thiết bị và mức chất lượng khác nhau trong Unity

Một sân chơi được chiếu sáng đẹp trong Unity Editor chưa chắc giữ nguyên kết quả trên điện thoại. Ở mức **High**, nhân vật có bóng đổ, đèn phụ làm sáng cổng và mặt sàn nhận phản xạ. Khi chuyển sang **Low**, bóng có thể biến mất, khu vực tối không còn đủ rõ để di chuyển hoặc GPU không đạt tốc độ khung hình mục tiêu. Một cảnh đúng trên máy phát triển cũng có thể khác ở bản build do **render pipeline asset, shader variants, định dạng lightmap, Graphics API và khả năng GPU**.

Trong chương **Ánh sáng** của module **GAME_UNITY**, bài này hướng dẫn **kiểm tra ánh sáng có phương pháp** trên nhiều thiết bị và mức chất lượng. Công việc kết nối Scene, prefab, material/shader, C# và MonoBehaviour, camera, hệ vật lý/di chuyển, tài nguyên đã import và đo hiệu năng trên thiết bị phát hành. Trọng tâm là lập **ma trận test, giữ điều kiện so sánh công bằng, nhận biết lỗi thị giác và đo CPU/GPU**, không phải thay thế các bài dạy dựng đèn hay bake GI từ đầu.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Xác định các thành phần ánh sáng cần kiểm tra ở **Low/Medium/High** và trên từng **thiết bị thật**.
2. Phân biệt ảnh hưởng của **Realtime, Baked và Mixed lighting**, lightmap, Light Probes, Reflection Probes, shadow và post-processing.
3. Hiểu mối quan hệ **Project Settings > Graphics**, **Quality**, **URP/HDRP Pipeline Asset**, camera/renderer và shader material.
4. Tạo bộ **ảnh đối chứng có thể lặp lại**: cùng camera, Scene, thời điểm, độ phân giải và trạng thái ánh sáng.
5. Đọc **CPU/GPU frame time**, p95/p99, bộ nhớ và tình trạng nóng máy; xác định khi nào cần tối ưu shadow, additional lights hoặc render scale.
6. Viết MonoBehaviour đổi quality level để phục vụ kiểm thử mà không nhầm cấu hình Editor với cấu hình Player.
7. Lập tiêu chí **Go/No-Go** cho một Scene ở desktop và mobile, có bài thực hành và đáp án tự đối chiếu.

## 2. Kiểm tra chất lượng ánh sáng nghĩa là kiểm tra điều gì?

Một phép thử hoàn chỉnh cần trả lời **ba** câu hỏi khác nhau.

| Góc nhìn | Câu hỏi | Ví dụ kết quả cần ghi |
| --- | --- | --- |
| **Đúng chức năng** | Vật thể, lối đi, cạm bẫy và mục tiêu có còn nhìn rõ? | Bóng đổ có thể giảm nhưng vùng nguy hiểm vẫn nhận biết được. |
| **Đúng hình ảnh** | Ánh sáng, màu, material, GI và hậu kỳ có gần thiết kế mong muốn? | Không xuất hiện light leak, banding, bóng răng cưa hoặc vật liệu hồng. |
| **Đúng hiệu năng** | Có đạt CPU/GPU frame budget, bộ nhớ và ổn định lâu dài? | GPU p95 nằm dưới ngưỡng; không tụt FPS sau khi máy nóng. |

**Không đồng nhất High với “đúng” và Low với “lỗi”.** Nếu kế hoạch sản phẩm cho phép Low tắt shadow mềm, đó là khác biệt dự kiến. Nhưng nếu một bóng tối là dấu hiệu gameplay báo kẻ địch sắp tấn công, bản Low phải có **tín hiệu thay thế đủ rõ**, thay vì vô tình làm mất thông tin người chơi cần.

Trong bug report, nên ghi cả **Expected** và **Observed** theo mức chất lượng, không chỉ đính kèm ảnh “sáng hơn/tối hơn”.

## 3. Chốt ma trận thiết bị, quality và cảnh thử

Đầu tiên xác định **thiết bị tối thiểu**, **thiết bị phổ biến** và **thiết bị cấu hình cao** thuộc phạm vi phát hành thực. Không dùng tên “Android Low” để thay thế thông số GPU/Graphics API của thiết bị.

| Nhóm thử | Build | Quality được thử | Vai trò |
| --- | --- | --- | --- |
| Desktop tham chiếu | Standalone đúng Graphics API mục tiêu | DesktopHigh, DesktopMedium | Baseline hình ảnh và chất lượng cao. |
| Android tối thiểu được hỗ trợ | Android Player trên phần cứng thật | MobileLow | Xác nhận tính đọc được của cảnh và ngân sách tối thiểu. |
| Android trung bình | Android Player trên phần cứng thật | MobileLow, MobileMedium | Phát hiện khác biệt preset, shadow và light limits. |
| iOS mục tiêu, nếu có | iOS Player trên thiết bị thật | MobileLow, MobileHigh nếu hỗ trợ | Xác nhận shader/backend và hiệu năng nền tảng. |

Các tên **DesktopHigh/MobileLow** chỉ là *ví dụ tên quality level do nhóm tự đặt*, không phải preset luôn có sẵn trong Unity. Một dự án không cần thử các target không phát hành, nhưng phải thử **mọi tổ hợp target/quality thực sự được người dùng chọn**.

### 3.1. Tập Scene đại diện

Đừng chỉ đo một phòng trống với một đèn.

| Scene hoặc vùng | Tình huống cần quan sát |
| --- | --- |
| **Sân ngoài trời** | Directional Light, bóng vật thể động trên nền, cascades/distance, reflection. |
| **Hành lang tối** | Point/Spot Lights, bóng đèn phụ, material tối và độ tương phản lối đi. |
| **Phòng trong nhà dùng GI** | Lightmap, light leak, Light Probes trên nhân vật di động, vùng chuyển tiếp. |
| **Cảnh đông người/particle** | Additional lights, transparent objects, overdraw và GPU load. |
| **Cảnh có nhiều camera hoặc UI** | Camera stacking, minimap, post FX/tone mapping và sáng tối giao diện. |

Mỗi tổ hợp chọn **điểm đo cố định**: Transform camera, hướng nhìn, vị trí nhân vật/đèn, thời điểm hiệu ứng và thời gian chạy. Ghi thêm điều kiện như **day/night phase**, chất lượng render scale và việc sử dụng auto-exposure, nếu dự án có.

## 4. Tìm nguồn cấu hình ánh sáng đang có hiệu lực

Các hệ Unity khác nhau chi phối các phần khác nhau của hình cuối. Trước khi so sánh, cần biết **setting nào thực sự đang điều khiển frame**.

### 4.1. Render pipeline và quality level

| Nơi cấu hình | Cần kiểm tra | Điểm dễ nhầm |
| --- | --- | --- |
| **Project Settings > Graphics** | Render Pipeline Asset mặc định, cấu hình đồ họa chung. | Asset ở Graphics có thể bị quality level ghi đè. |
| **Project Settings > Quality** | Các quality levels và lựa chọn dùng cho từng nền tảng; pipeline asset của từng level khi có. | Editor đang dùng một level khác với bản build trên thiết bị. |
| **URP Asset / Renderer Asset** | Main/additional lights, shadow settings, render scale, MSAA, depth/opaque textures và renderer features tương ứng phiên bản. | Không phải mọi tùy chọn shadow từ Built-in `QualitySettings` đều là nơi điều khiển cuối cùng trong URP. |
| **HDRP Asset / Frame Settings** | Các tính năng ánh sáng, shadow, volume và khả năng hỗ trợ theo phần cứng. | HDRP không phải một preset URP “chất lượng cao” có thể áp nguyên cho mọi target. |
| **Camera / Volume** | HDR, post-processing, tonemapping, exposure, fog, clear/stacking và culling. | Scene sáng khác nhau vì Volume/camera, không chỉ vì Light component. |
| **Lighting Settings / Lightmapping** | GI, lightmap bake, Light Probes, Reflection Probes và dữ liệu đã bake. | Đổi quality level **không tự bake lại** dữ liệu ánh sáng. |

**Thứ tự kiểm tra:** xem pipeline **đang hoạt động ở quality hiện tại**, rồi xem pipeline asset/renderer/camera, sau đó mới kiểm tra Light, material và dữ liệu GI. Tùy phiên bản Unity, menu có thể nằm trong **Build Profiles** hoặc **Build Settings** và giao diện URP/HDRP khác nhau.

### 4.2. Không tự suy đoán việc một setting được áp dụng

Ví dụ:

- Trong Built-in, shadow distance/quality thường gắn với Quality Settings; trong URP, phần lớn kiểm soát shadow được đặt trong **URP Asset** tương ứng.
- Có thể đặt **hai URP Pipeline Asset** với shadow distance khác nhau rồi gán cho hai quality level, nếu phiên bản và cấu hình dự án cho phép.
- Một Scene có material shader chỉ tương thích với Built-in có thể **màu hồng** ở URP/HDRP; hạ quality không sửa được shader thiếu pass.
- **Color Space: Gamma/Linear** thường là cấu hình dự án/build, không phải một “quality toggle” tùy tiện thay giữa hai level trong lúc chơi.

Khi chỉnh một preset, hãy ghi **giá trị thực tế** của asset được chọn; đừng chỉ ghi “đã bật Low”.

## 5. Baked, Mixed và Realtime: các sai khác cần tìm

| Kiểu chiếu sáng | Nội dung cốt lõi | Điều cần kiểm trên thiết bị |
| --- | --- | --- |
| **Realtime** | Đèn/đối tượng tương tác được đánh giá theo khả năng realtime của pipeline. | Shadow quality/distance, additional lights, số đèn ảnh hưởng mỗi object, GPU cost. |
| **Baked** | Đóng góp đã tính trước vào dữ liệu GI/lightmap cho static geometry theo cấu hình bake. | Lightmap texture/format, UV, độ phân giải, light leak, bề mặt bị mờ và memory. |
| **Mixed** | Kết hợp phần bake và realtime theo Lighting Mode/đối tượng. | Shadowmask/Subtractive/Baked Indirect hoặc mode tương ứng phiên bản/pipeline; đối tượng động có nhận chiếu sáng đúng? |

**Baked không có nghĩa “miễn phí”.** Lightmap chiếm texture memory/bandwidth, có chi phí tải vào RAM/GPU và có thể gây artifact khi nén/giảm độ phân giải. Nhưng baked thường giúp giảm công việc tính ánh sáng động khi nội dung phù hợp.

### 5.1. Light Probes và đối tượng di chuyển

Một nhân vật chạy qua vùng phòng đã bake không tự trở thành một phần của lightmap tĩnh. Light Probes cung cấp xấp xỉ ánh sáng tại các vị trí trong không gian cho đối tượng động có cấu hình nhận probes tương ứng.

Khi test:

1. Đặt một nhân vật dynamic ở gần vùng sáng, trong bóng tối và tại cửa nối hai phòng.
2. Kiểm tra **MeshRenderer > Light Probes** hoặc cấu hình tương ứng trên Renderer.
3. Xác minh probe groups bao phủ những nơi nhân vật thực sự đứng; vùng ngoài tập probes có thể cho kết quả không mong muốn.
4. Kiểm tra blending/chuyển vùng: mặt nhân vật không nên đổi sáng đột ngột khi bước qua cửa, trừ khi thiết kế có chủ đích.
5. Đừng dùng **Realtime Light** để “vá” một vùng Light Probe thiếu dữ liệu trước khi kiểm tra thiết lập bake.

### 5.2. Reflection Probes và tính nhất quán material

Material kim loại, mặt sàn bóng hoặc kính có thể trông tối/sai khi:

- Reflection Probe bị thiếu/không bao phủ đúng vùng;
- probe không được cập nhật theo kịch bản chuyển thời gian trong game;
- chế độ reflection, cubemap, nén HDR hoặc shader khác giữa target;
- quality level tắt một tính năng shader/lighting được sử dụng ở bản High.

Vì vậy, kiểm tra cả vật liệu **diffuse**, **metallic/smooth**, **transparent** và emissive; một cảnh chỉ có vật liệu mờ dễ che giấu lỗi reflection.

## 6. Bóng đổ: nơi khác biệt Low–High dễ nhận thấy

Shadow là nguyên nhân thường gặp của cả lỗi hình và chi phí GPU.

| Tham số | Khi giảm để tối ưu | Rủi ro hình ảnh |
| --- | --- | --- |
| **Shadow Distance** | Bớt vật thể phải vẽ shadow ở xa. | Bóng “bật/tắt” khi camera di chuyển, mất chiều sâu ở xa. |
| **Shadow Resolution / Atlas Size** | Giảm memory và chi phí render/shadow map. | Bóng răng cưa, nhòe, aliasing. |
| **Cascade Count / Splits** | Giảm một số chi phí tính/shadow tùy setup. | Bóng gần camera có thể kém chi tiết, ranh giới cascade rõ. |
| **Additional-light Shadows** | Bớt shadow passes của point/spot lights. | Đèn gần tường không còn bóng làm người chơi khó đoán khoảng cách. |
| **Soft Shadows** | Có thể giảm shader/filtering cost khi tắt. | Viền bóng cứng hơn; không nhất thiết sai chức năng. |
| **Light Culling / Per-object Lights** | Giảm số đèn tác động mỗi object. | Một số nguồn sáng phụ không còn chiếu vào vật thể. |

**Không có quy luật “giảm một nửa Shadow Distance sẽ tăng FPS gấp đôi”.** Chi phí phụ thuộc số caster/receiver, hướng camera, vùng hình học, renderer path và GPU. Cần đo từng thay đổi có kiểm soát.

### 6.1. Hai tình huống dễ bị báo nhầm

**Trường hợp 1 — bóng biến mất ở xa:** người thử nhìn thấy bóng của cây ở gần camera nhưng không thấy ở xa. Nếu MobileLow có Shadow Distance nhỏ hơn và thiết kế cho phép, đây có thể là **khác biệt dự kiến**. Nếu bóng của cây đánh dấu điểm ẩn nấp quan trọng, cần phương án hỗ trợ gameplay.

**Trường hợp 2 — “bóng bị hỏng” nhưng thực ra vật liệu hồng:** chuyển từ Built-in sang URP mà shader không tương thích; vấn đề shader/render pipeline khác với thiết lập shadow. Phải giải quyết đúng nguyên nhân thay vì tăng Shadow Resolution.

## 7. Màu sắc, HDR, exposure và hậu kỳ

Hai ảnh có thể khác đáng kể dù Light intensity giống nhau:

- **Color Space** (Linear/Gamma), cách xử lý ánh sáng và màu sRGB.
- **HDR**, tonemapping và exposure; auto-exposure có thể biến đổi theo khung hình.
- **Color grading**, ambient lighting, fog và môi trường.
- **Render scale**, antialiasing và post effects làm bóng/điểm sáng khác sắc nét.
- **Chất lượng texture/lightmap** và định dạng hỗ trợ trên GPU (HDR/sRGB/compression).
- **Độ sáng, chế độ màn hình và HDR display** của thiết bị thật.

### 7.1. Quy tắc so sánh hình ảnh

Không so ảnh High ở máy A với ảnh Low ở máy B rồi kết luận *mọi* khác biệt đến từ quality. Hãy tách hai phép thử:

1. **Cùng thiết bị, khác quality:** phát hiện thay đổi do preset/pipeline asset.
2. **Cùng quality, khác thiết bị:** phát hiện khác biệt platform, GPU, display và Graphics API.

Nếu auto-exposure đang hoạt động, chờ đủ thời gian để exposure ổn định hoặc dùng cấu hình kiểm thử cố định. Đối với hiệu ứng day/night, đặt thời gian trong ngày theo cùng một giá trị xác định; không đo ngẫu nhiên khi mặt trời đổi góc liên tục.

## 8. Chuẩn bị bộ ảnh đối chứng và hồ sơ thử nghiệm

Một **test case lặp lại được** cần ghi:

~~~text
Case ID: LIGHT-OUTDOOR-01
Scene: ForestCourtyard
Checkpoint camera: Shot_01 (vị trí + rotation cố định)
Gameplay state: PlayerIdle, 3 NPC, timeOfDay = 12:00
Lightmap/GI revision: Baked version của commit đang thử
Build: Android, Graphics API thực tế, phiên bản Unity/URP
Device: model/GPU/OS cụ thể
Quality: MobileLow
Resolution/renderScale: cấu hình thực tế
Warmup: đã chạy 60 giây sau khi load
Capture: frame cố định, chưa mở debug UI trên ảnh
Expected: lối đi rõ, bóng nhân vật đủ phân biệt, không light leak
Measured: GPU p95, CPU p95, memory và nhiệt độ/thermal state nếu có
~~~

### Quy trình thu ảnh

1. Dùng **cùng camera Transform/FOV** và cùng góc chiếu sáng; khóa chuyển động của các đối tượng liên quan hoặc dùng kịch bản lặp.
2. Chụp baseline trên một build đã biết tốt. Đặt tên có **scene, chất lượng, thiết bị, build revision và shot ID**.
3. Chụp lại từng cấu hình ở đúng thời điểm, cùng độ phân giải hoặc **ghi rõ** khác biệt để không lẫn artifact do resize.
4. Đặt ảnh cạnh nhau hoặc dùng công cụ diff với điều kiện so sánh thống nhất.
5. Đối với lỗi nhỏ (shadow acne, seam lightmap, artifact alpha), chụp **crop chi tiết**, nhưng vẫn giữ ảnh tổng thể để hiểu ngữ cảnh.

**Pixel diff không phải tiêu chí duy nhất.** Một renderer khác có thể tạo khác biệt pixel hợp lý do thuật toán shadow/tonemapping. Hãy sử dụng **mức chấp nhận hình ảnh** và **tính đọc được của gameplay**, không bắt buộc mọi pixel Low khớp High.

## 9. Đo hiệu năng ánh sáng: sử dụng frame time thay vì cảm giác

Mục tiêu 60 FPS tương ứng ngân sách xấp xỉ:

\[
T_{60} = 1000/60 \approx 16{,}67\ \mathrm{ms/frame}
\]

Mục tiêu 30 FPS:

\[
T_{30} = 1000/30 \approx 33{,}33\ \mathrm{ms/frame}
\]

| Chỉ số | Ý nghĩa | Vì sao cần |
| --- | --- | --- |
| **CPU frame time** | Thời gian liên quan công việc CPU cho frame. | Xác định nghẽn scripts, rendering submission, culling, physics. |
| **GPU frame time** | Thời gian GPU dựng frame, nếu backend/công cụ hỗ trợ đo. | Theo dõi chi phí shadow maps, lighting, overdraw, post FX. |
| **p95/p99 frame time** | Mốc percentile của phân phối frame time. | Phát hiện các khung chậm bị FPS trung bình che mất. |
| **Memory** | Dữ liệu texture/lightmap, shadow targets, buffers và các phần liên quan. | Tránh thiếu RAM/VRAM hoặc thiết bị bị đóng ứng dụng. |
| **Thermal / sustained performance** | Tình trạng sau khi máy chạy đủ lâu và nóng lên. | Mobile có thể nhanh ở phút đầu nhưng chậm sau vài phút. |

**Đừng cộng CPU time + GPU time để suy ra frame time** như hai công đoạn tuần tự tuyệt đối: CPU/GPU có thể xử lý chồng lấn theo pipeline, với sync và giới hạn khác nhau. Xác định **nút thắt thực** bằng Profiler/công cụ GPU thay vì lấy tổng hai con số.

### 9.1. Kịch bản số

Một Scene MobileLow chạy trên thiết bị Android đích có số liệu minh họa:

| Chỉ số | Trước điều chỉnh bóng | Sau điều chỉnh |
| --- | ---: | ---: |
| CPU p95 | 10,2 ms | 10,0 ms |
| GPU p95 | 20,5 ms | 14,4 ms |
| Mục tiêu GPU p95 | ≤ 16,67 ms | ≤ 16,67 ms |
| Dự phòng mong muốn | 2,0 ms | 2,0 ms |

- **Trước:** GPU p95 20,5 ms **vượt 3,83 ms** so với ngưỡng 60 FPS; GPU có khả năng là bottleneck trong tình huống này.
- **Sau:** GPU p95 14,4 ms **thấp hơn ngưỡng 2,27 ms** và vượt qua mục tiêu để lại **ít nhất 2 ms dự phòng**.
- Không thể kết luận chỉ từ bảng rằng tối ưu shadow là nguyên nhân **duy nhất** nếu trong lúc thử còn thay đổi camera, nhiệt độ, FPS cap hoặc nội dung Scene.
- Những số liệu trên là **dữ kiện thực hành giả định**, không phải kết quả benchmark một thiết bị hay phiên bản URP cụ thể.

### 9.2. Đo thế nào để có ý nghĩa?

1. Chạy **Player build** trên thiết bị mục tiêu, ưu tiên development/profiling build được cấu hình phù hợp; Editor có chi phí và cơ chế render khác.
2. Cho chạy phần mở màn/warmup trước khi lấy mẫu. Lặp lại cùng một **camera path** hoặc ghi hình một điểm nhìn cố định.
3. Thu **đủ thời lượng**: đoạn đầu ít nhất vài chục giây để phân tích, sau đó thử liên tục nhiều phút để xem thermal throttling (tùy yêu cầu sản phẩm).
4. Ghi **quality level, URP asset, shadow distance, render scale, resolution, VSync/frame cap**, build revision và điều kiện thiết bị.
5. Thay đổi **một nhóm cấu hình mỗi lần**, ví dụ chỉ shadow resolution hoặc additional light shadows, rồi đo lại.
6. Kiểm tra **Frame Debugger** để thấy các draw/pass; dùng **Profiler** và GPU tool để đo chi phí, vì Frame Debugger giúp chẩn đoán cấu trúc render nhưng không thay thiết bị đo thời gian.

Với máy mobile, tắt VSync hoặc nâng frame cap chỉ để làm đẹp benchmark có thể không phản ánh điều kiện phát hành. Hãy đo theo **chế độ người chơi sẽ sử dụng** và, nếu cần, thêm một bài kiểm tra không bị cap để xác định headroom.

## 10. C#: chuyển quality level có kiểm soát trong Play Mode

Để tránh thao tác sai preset trong lúc test, tạo **`LightingQualityTestSwitcher.cs`** và gắn lên một GameObject debug. Nút UI có thể gọi `ApplyByName("MobileLow")` hoặc `NextQuality()`.

~~~csharp
using System;
using UnityEngine;
using UnityEngine.Rendering;

public sealed class LightingQualityTestSwitcher : MonoBehaviour
{
    [SerializeField] private string startupQualityName = "";

    private void Start()
    {
        if (!string.IsNullOrEmpty(startupQualityName))
        {
            ApplyByName(startupQualityName);
        }

        LogActiveConfiguration();
    }

    public void ApplyByName(string qualityName)
    {
        if (string.IsNullOrWhiteSpace(qualityName))
        {
            Debug.LogWarning("Chưa nhập tên quality level.", this);
            return;
        }

        string[] names = QualitySettings.names;
        int index = Array.IndexOf(names, qualityName);
        if (index < 0)
        {
            Debug.LogError(
                $"Không tồn tại Quality: {qualityName}", this);
            return;
        }

        QualitySettings.SetQualityLevel(
            index, applyExpensiveChanges: true);

        LogActiveConfiguration();
    }

    public void NextQuality()
    {
        int count = QualitySettings.names.Length;
        if (count == 0) return;

        int next = (QualitySettings.GetQualityLevel() + 1) % count;
        QualitySettings.SetQualityLevel(
            next, applyExpensiveChanges: true);

        LogActiveConfiguration();
    }

    [ContextMenu("Log Active Lighting Quality")]
    public void LogActiveConfiguration()
    {
        int index = QualitySettings.GetQualityLevel();
        string[] names = QualitySettings.names;
        string qualityName = index >= 0 && index < names.Length
            ? names[index]
            : "(unknown)";

        RenderPipelineAsset pipeline =
            GraphicsSettings.currentRenderPipeline;

        string pipelineName = pipeline != null
            ? pipeline.name
            : "Built-in / no SRP asset";

        Debug.Log(
            $"Quality={qualityName}, " +
            $"Pipeline={pipelineName}, " +
            $"Platform={Application.platform}, " +
            $"GPU={SystemInfo.graphicsDeviceName}, " +
            $"GraphicsAPI={SystemInfo.graphicsDeviceType}, " +
            $"Screen={Screen.width}x{Screen.height}",
            this);
    }
}
~~~

**Cách dùng và giới hạn:**

- Tạo các quality levels thật trong **Project Settings > Quality**, cấu hình pipeline asset/renderer nếu dự án sử dụng URP/HDRP, rồi gán tên chính xác trong Inspector.
- `SetQualityLevel(index, true)` yêu cầu Unity áp dụng các thay đổi quality cần thiết, **không bảo đảm** những hệ tự viết của game (VFX, post FX custom, asset variants) sẽ tự đồng bộ nếu chúng không lắng nghe thay đổi.
- Log in ra pipeline **hiện hành** để tránh nhầm Graphics default với Quality override. Với SRP, giá trị tên asset **không tự cho biết từng tùy chọn shadow**; mở asset đó để xác nhận.
- Lệnh `NextQuality` đi qua **mọi quality level trong project**, kể cả preset không dành cho thiết bị đang chạy. Trong bản kiểm thử phát hành, nên giới hạn danh sách theo target và ghi nhận các level được phép, thay vì phát hành nguyên nút debug cho người chơi.
- Không gọi `SetQualityLevel` liên tục mỗi frame. Việc đổi preset/render pipeline asset có thể gây tái cấu hình render, shader warmup hoặc spike; chuyển một lần rồi đợi hệ thống ổn định trước khi đo.
- Script **không tạo ảnh đối chứng tự động** và không chứng minh GPU performance; kết hợp với camera checkpoints, ảnh chụp và Profiler.

Nếu dự án sử dụng Input System/PlayerInput, có thể gán nút hoặc action debug để gọi các phương thức trên thay vì đọc phím trực tiếp. Không đưa debug switcher vào bản phát hành nếu nó cho phép chọn preset ngoài phạm vi sản phẩm.

## 11. Kiểm thử toán ngân sách frame time bằng EditMode

Tách quy tắc đánh giá frame budget thành utility thuần C# để unit test. Tạo **`FrameBudgetMath.cs`**:

~~~csharp
using System;

public static class FrameBudgetMath
{
    public static double TargetMilliseconds(int targetFps)
    {
        if (targetFps <= 0)
            throw new ArgumentOutOfRangeException(nameof(targetFps));

        return 1000.0 / targetFps;
    }

    public static bool MeetsBudgetWithReserve(
        double measuredP95Milliseconds,
        int targetFps,
        double reserveMilliseconds)
    {
        if (double.IsNaN(measuredP95Milliseconds) ||
            double.IsInfinity(measuredP95Milliseconds) ||
            measuredP95Milliseconds < 0 ||
            double.IsNaN(reserveMilliseconds) ||
            double.IsInfinity(reserveMilliseconds) ||
            reserveMilliseconds < 0)
        {
            throw new ArgumentOutOfRangeException(
                nameof(measuredP95Milliseconds));
        }

        return measuredP95Milliseconds + reserveMilliseconds
               <= TargetMilliseconds(targetFps);
    }
}
~~~

Trong test assembly EditMode dùng Unity Test Framework/NUnit, tạo **`FrameBudgetMathTests.cs`**:

~~~csharp
using System;
using NUnit.Framework;

public sealed class FrameBudgetMathTests
{
    [Test]
    public void SixtyFps_HasAboutSixteenPointSixSevenMs()
    {
        Assert.That(
            FrameBudgetMath.TargetMilliseconds(60),
            Is.EqualTo(16.6666667).Within(0.0001));
    }

    [Test]
    public void OptimizedLighting_MeetsTwoMsReserve()
    {
        Assert.IsFalse(FrameBudgetMath.MeetsBudgetWithReserve(
            20.5, 60, 2.0));

        Assert.IsTrue(FrameBudgetMath.MeetsBudgetWithReserve(
            14.4, 60, 2.0));
    }

    [Test]
    public void InvalidInput_IsRejected()
    {
        Assert.Throws<ArgumentOutOfRangeException>(() =>
            FrameBudgetMath.TargetMilliseconds(0));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            FrameBudgetMath.MeetsBudgetWithReserve(
                double.NaN, 60, 2.0));
    }
}
~~~

Đây là kiểm thử **toán học và quy tắc nghiệm thu**, không đo GPU. Nếu biểu đồ GPU p95 trên thiết bị không đáng tin hoặc backend không hỗ trợ, sử dụng thêm công cụ profiling của nền tảng và khung thời gian end-to-end; không bịa số GPU từ một sample trong Editor.

## 12. Bài thực hành: sân ngoài trời ở hai chất lượng

### Dữ kiện

Tạo Scene **`ForestCourtyard`** gồm nền Static, vài khối đá/cây, một nhân vật di chuyển, một **Directional Light** mô phỏng mặt trời và hai **Point Light** gần cổng. Gắn material sáng/tối và một vật thể kim loại để kiểm tra reflection. Tạo camera checkpoint `Shot_01` nhìn qua cổng, cùng một đường chạy ngắn của Player.

Tạo hai quality levels cho một dự án URP mẫu:

| Tham số | MobileLow | DesktopHigh |
| --- | --- | --- |
| URP Asset | `URP_MobileLow` | `URP_DesktopHigh` |
| Render Scale | 0,85 (minh họa) | 1,0 |
| Main-light shadows | Có, chất lượng vừa đủ | Có, chất lượng cao hơn |
| Additional-light shadows | Tắt nếu không làm mất tín hiệu quan trọng | Bật cho đèn cần thiết |
| Shadow Distance | 20 đơn vị (minh họa) | 60 đơn vị |
| Baked GI / Light Probes | Giữ dữ liệu bake/probes hợp lệ | Giữ dữ liệu bake/probes hợp lệ |
| Post-processing | Giới hạn hiệu ứng tốn GPU | Chất lượng được phép cao hơn |

Các giá trị chỉ phục vụ **thí nghiệm**, không phải khuyến nghị áp dụng cho mọi game. Gán pipeline asset cho **đúng quality level**, kiểm tra khả năng hỗ trợ của URP phiên bản dự án và xây bản build đúng target.

### Các bước

1. Bake ánh sáng theo thiết kế Scene; kiểm tra UV lightmap cho object Static, bố trí Light Probe Groups ở đường chạy nhân vật và Reflection Probe tại vật liệu kim loại.
2. Chốt **cùng phiên bản Scene/lightmap**, camera `Shot_01`, thời gian mô phỏng mặt trời, trạng thái NPC và shader/material.
3. Chụp baseline **DesktopHigh** và ghi log từ `LightingQualityTestSwitcher`. Kiểm tra bóng cây, bóng nhân vật, khu vực cổng, ánh sáng trên người và phản xạ.
4. Chuyển **MobileLow trên cùng desktop** để so sánh tác động của preset trước khi so thiết bị. Ghi khác biệt được phép và lỗi không được phép.
5. Build cho **desktop** và **thiết bị Android mục tiêu** (nếu mục tiêu dự án). Ở mobile, xem bóng, độ rõ đường đi, ánh sáng Point Light và màu material có tương thích.
6. Dùng Profiler đo CPU/GPU p95 ở một camera path giống nhau, sau thời gian warmup; sau đó chạy lâu hơn để xem sustained performance/thermal.
7. Giả định GPU p95 ban đầu **20,5 ms** ở MobileLow. Hãy chỉnh **một** nhóm cài đặt shadow (ví dụ shadow distance hoặc additional-light shadows), đo lại. Trong dữ liệu bài tập, giả sử kết quả **14,4 ms**.
8. Kiểm tra sau tối ưu: cảnh không mất tín hiệu gameplay, ánh sáng trên Player không bị sai, bóng không “pop” quá mức; lưu ảnh trước/sau.
9. Chạy `FrameBudgetMathTests`. Tổng hợp kết quả **Go/No-Go**, nếu một máy tối thiểu không đạt thì giữ cấu hình an toàn hoặc giảm thêm chi phí trước khi phát hành.

### Câu hỏi và đáp án tự đối chiếu

| Câu hỏi | Đáp án |
| --- | --- |
| Mục tiêu 60 FPS tương đương bao nhiêu ms/frame? | **Khoảng 16,67 ms**. |
| GPU p95 = 20,5 ms vượt ngưỡng bao nhiêu? | **Khoảng 3,83 ms**. |
| GPU p95 = 14,4 ms còn cách ngưỡng bao nhiêu? | **Khoảng 2,27 ms**, đủ dự phòng 2 ms trong mô hình bài tập. |
| CPU p95 = 10,2 ms, GPU p95 = 20,5 ms có được cộng thành 30,7 ms không? | **Không**; công việc CPU/GPU có thể chồng lấn, cần đo frame thực và bottleneck. |
| Bật MobileLow có tự bake lại lightmap không? | **Không**; dữ liệu bake không tự thay theo quality. |
| Nhân vật dynamic đi vào phòng dùng baked lightmap nên kiểm gì? | **Light Probes** và cấu hình Renderer nhận ánh sáng từ probes, cùng các light realtime/mixed nếu có. |
| Bóng biến mất xa camera ở Low có luôn là bug không? | **Không**, nếu shadow distance giảm có chủ đích và gameplay vẫn đọc được. |
| Hình ảnh Editor đúng có đủ để kết luận Android pass không? | **Không**; cần Player build, Graphics API/GPU và dữ liệu đo trên thiết bị. |
| Một quality level High sáng hơn Low có chắc do Light intensity khác? | **Không**; có thể do pipeline asset, tone mapping, exposure, reflection, shadows hoặc post FX. |

## 13. Ma trận chẩn đoán lỗi và quyết định tối ưu

| Hiện tượng | Khả năng nguyên nhân | Cách xác minh/sửa |
| --- | --- | --- |
| Vật thể màu hồng ở MobileLow | Shader/pass không tương thích pipeline hoặc variant thiếu trong build. | Kiểm tra material, URP/HDRP tag, Player log, shader stripping/target. |
| Bóng cây biến mất khi lùi camera | Shadow distance/cascade của preset. | Ghi vị trí mốc, kiểm tra URP Asset, thử tăng khoảng cách có đo GPU. |
| Bóng nhấp nháy/răng cưa | Shadow resolution, bias, cascades hoặc độ sâu. | So sánh từng tham số, xem Frame Debugger và thiết bị thật. |
| Một vùng sáng sai trên mobile | Additional lights bị giới hạn, shader lighting path hoặc bóng đèn phụ tắt. | Kiểm tra light limits, renderer path và các đèn có ảnh hưởng thực. |
| Vết sáng/bóng lem trên nền Static | Lightmap UV lỗi, độ phân giải bake hoặc light leak. | Xem texel density, UV charts, lightmap visualization và bake. |
| Nhân vật tối hơn mặt đất đã bake | Light Probes thiếu/Renderer không nhận probes. | Đặt probes trên đường đi và thử cùng một vị trí Player. |
| Kim loại/đồ bóng bị đen | Reflection Probe/skybox/material không phù hợp hoặc texture bị sai format. | Kiểm tra probes, import HDR/texture, shader và lighting environment. |
| Cảnh vàng/cháy sáng trên máy này | Tonemapping/exposure, HDR/display và color management. | Khóa exposure khi test, ghi thông số màn hình và pipeline. |
| GPU chậm khi có nhiều đèn | Shadow passes, additional lights, overdraw/post FX. | Profile GPU, tắt từng nhóm tính năng, so sánh p95. |
| Ảnh Low mờ dù ánh sáng đúng | Render scale/antialiasing hoặc texture import giảm kích thước. | Phân biệt lỗi render resolution với lỗi lighting. |
| Build khác Editor dù cùng tên quality | Quality index/pipeline asset/Graphics API hoặc build shader khác. | Log tên quality, pipeline, GPU/API từ Player và kiểm tra asset thực. |
| Sau vài phút FPS giảm | Thermal throttling, tăng memory hoặc workload thay đổi. | Test thời gian dài trên thiết bị thật, theo dõi nhiệt và frame time. |

## 14. Tiêu chí nghiệm thu và bàn giao

Trước khi đưa cấu hình ánh sáng vào bản phát hành, yêu cầu tối thiểu:

- **Đủ tổ hợp thực sự được hỗ trợ:** các mức chất lượng người chơi có thể chọn đã được thử trên nhóm GPU/thiết bị mục tiêu.
- **Có baseline tái lập:** cùng Scene, camera, trạng thái nhân vật, Lightmap revision và điều kiện render; ảnh trước/sau có mã nhận dạng.
- **Có ngưỡng thị giác:** hướng đi, vật nguy hiểm, mục tiêu và UI vẫn đọc được ở Low, dù shadow/post FX khác High.
- **Có số liệu Player build:** CPU/GPU frame time và percentile, memory, sustained performance, không chỉ FPS trong Editor.
- **Có ownership thay đổi:** mỗi hiệu chỉnh được ghi vào đúng Quality/URP/HDRP Asset, Volume, Lighting Settings hoặc import asset; version control giữ dữ liệu bake và metadata cần thiết.
- **Có đường rollback:** nếu preset mới gây lỗi hình/hiệu năng trên thiết bị tối thiểu, giữ được cấu hình trước đó và log các khác biệt chưa được xử lý.

Một báo cáo ngắn nên chứa **Case ID, thiết bị/GPU, build revision, quality, pipeline asset, screenshot, CPU/GPU p95, memory, Expected/Observed, kết luận Pass/Fail và chủ sở hữu**. Không cần nhiều trang văn bản nếu dữ liệu đủ để người khác lặp lại phép thử.

## Ghi nhớ

**Kiểm tra ánh sáng là kiểm tra tính đúng của hình ảnh, tính đọc được của gameplay và chi phí render trên thiết bị thực.** Hãy xác định pipeline asset đang hiệu lực theo **Graphics + Quality**, so sánh cùng Scene/camera/trạng thái ánh sáng, phân biệt lỗi baked GI/Light Probes/shadow/post-processing và đo **CPU/GPU p95, bộ nhớ, khả năng duy trì FPS khi máy nóng**. Preset Low được phép đơn giản hơn High, nhưng không được âm thầm làm mất thông tin gameplay quan trọng. Mọi quyết định chỉnh đèn hay shadow phải có ảnh đối chứng và phép đo từ Player build trên thiết bị đích.
