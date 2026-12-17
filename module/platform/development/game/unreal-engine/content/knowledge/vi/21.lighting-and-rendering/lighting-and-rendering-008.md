# Tổ chức scalability và các mức chất lượng theo nhóm thiết bị

Trong Unreal Engine, cùng một màn chơi có thể chạy trên điện thoại phổ thông, điện thoại cao cấp và PC nhưng ngân sách tính toán, bộ nhớ, độ phân giải và khả năng hỗ trợ tính năng kết xuất rất khác nhau. **Scalability** là cơ chế điều chỉnh mức chi tiết hình ảnh theo nhóm thiết lập; **Device Profiles** xác định cấu hình phù hợp với loại thiết bị; còn **Game User Settings** cho phép áp dụng và lưu lựa chọn của người chơi. Khi tổ chức đúng ba lớp này, nhóm phát triển có thể giữ nhịp khung hình ổn định mà vẫn bảo toàn những yếu tố hình ảnh quan trọng của trò chơi.

Bài học thuộc chương **Ánh sáng và kết xuất** của module **GAME_UNREAL_ENGINE**: phát triển và phát hành trò chơi bằng Unreal Engine với Blueprint và C++, tổ chức Actor, Component và Gameplay Framework, xây dựng màn chơi, hiệu ứng Niagara và hoạt ảnh, kiểm thử, đo hiệu năng và đóng gói cho nền tảng đích. Trọng tâm ở đây là **thiết kế, cấu hình và kiểm chứng các mức chất lượng đồ họa theo nhóm thiết bị**, đặc biệt là những hạng mục ánh sáng, bóng đổ và hiệu ứng kết xuất.

Sau bài học, người học có thể:

- Phân biệt nhóm chất lượng `sg.*`, cấu hình nền tảng và Device Profile, cùng thiết lập đồ họa do người chơi chọn.
- Xây dựng các mức chất lượng từ ngân sách thời gian khung hình và khả năng thực tế của thiết bị.
- Cấu hình `DefaultScalability.ini` và `DefaultDeviceProfiles.ini` ở mức cơ bản, biết giới hạn của mỗi lớp.
- Đo, so sánh và xác nhận hiệu năng trên bản build chạy ở thiết bị đích.

## 1. Hiểu đúng scalability trong Unreal Engine

**Scalability group** gom nhiều console variable (CVar) liên quan thành một mức chất lượng. Ví dụ, đổi `sg.ShadowQuality` có thể điều chỉnh một tập thông số bóng đổ thay vì sửa từng CVar thủ công. Nhờ đó, trò chơi có thể dùng một bộ preset dễ kiểm soát khi chạy trên nhiều cấu hình phần cứng.

Các mức chất lượng thông dụng của những nhóm `sg.*Quality` là:

| Giá trị | Tên mức | Cách sử dụng |
| --- | --- | --- |
| `0` | Low | Ưu tiên chi phí thấp, chấp nhận giảm độ chi tiết. |
| `1` | Medium | Cân bằng chất lượng và hiệu năng. |
| `2` | High | Chất lượng cao hơn khi thiết bị đáp ứng ngân sách. |
| `3` | Epic | Chất lượng rất cao; cần đo trên phần cứng phù hợp. |
| `4` / `Cine` | Cinematic | Dành cho kết xuất điện ảnh hoặc quy trình đặc biệt; không mặc định là preset chơi game. |

**Ngoại lệ quan trọng:** `sg.ResolutionQuality` biểu thị chất lượng độ phân giải kết xuất, thường dưới dạng tỷ lệ phần trăm (chẳng hạn `70` hoặc `85`); **không** dùng thang `0–3` như `sg.ShadowQuality`. Hiệu lực thực tế của tỷ lệ này còn phụ thuộc đường kết xuất, hệ thống upscale và cơ chế dynamic resolution đang bật.

Những nhóm thường phải xét đến khi tổ chức mức chất lượng:

| Nhóm | Tác động thường thấy | Điều cần chú ý khi đánh đổi |
| --- | --- | --- |
| `sg.ViewDistanceQuality` | Khoảng cách thể hiện đối tượng và một số mức độ chi tiết | Giảm quá mạnh khiến vật thể xuất hiện đột ngột, ảnh hưởng quan sát trong gameplay. |
| `sg.ShadowQuality` | Chất lượng và chi phí bóng động | Chi phí phụ thuộc loại ánh sáng, số nguồn sáng, số đối tượng đổ bóng và phương pháp shadow. |
| `sg.GlobalIlluminationQuality` | Chất lượng chiếu sáng gián tiếp | Chỉ hiệu quả với các tính năng GI tương thích và được bật cho nền tảng. |
| `sg.ReflectionQuality` | Mức chất lượng phản chiếu | Phản chiếu có thể đắt ở cảnh nhiều vật liệu bóng và bề mặt phản xạ. |
| `sg.PostProcessQuality` | Bloom, ambient occlusion và nhiều hiệu ứng hậu kỳ | Phải so sánh cùng các yêu cầu về độ rõ và khả năng đọc giao diện. |
| `sg.TextureQuality` | Chất lượng texture, chủ yếu qua thiết lập liên quan mip/streaming | Thường ảnh hưởng bộ nhớ và băng thông; không được coi là nút tăng FPS trong mọi trường hợp. |
| `sg.EffectsQuality` | Chất lượng một số hiệu ứng, translucency và hạng mục liên quan | Niagara có thêm scalability riêng theo effect/system/emitter và cần được cấu hình đồng bộ. |
| `sg.FoliageQuality` | Mật độ một số loại cây cỏ và foliage | Density scaling chỉ tác dụng với asset/cơ chế có hỗ trợ và đã cấu hình cho phép. |
| `sg.AntiAliasingQuality` | Mức chất lượng khử răng cưa hoặc kỹ thuật liên quan | Tính tương thích phụ thuộc AA/upscaler và renderer được chọn. |
| `sg.ShadingQuality` | Một số phép tính và đặc trưng shading | Hiệu lực thay đổi theo vật liệu và đường kết xuất thực tế. |

**Scalability không phải công tắc thay đổi khả năng phần cứng.** Một tính năng như Lumen, Nanite, Virtual Shadow Maps hoặc hardware ray tracing chỉ có thể được dùng khi phiên bản Unreal Engine, RHI, thiết bị và cấu hình build hỗ trợ. Chuyển `sg.GlobalIlluminationQuality` lên `3` không tự tạo ra Lumen trên thiết bị không hỗ trợ; nhiều tính năng phải được quyết định từ Project Settings, thiết lập nền tảng và quá trình cook shader/asset.

## 2. Từ ngân sách khung hình đến nhóm thiết bị

Trước khi đặt tên “Low”, “Mid” hay “High”, cần trả lời ba câu hỏi: trò chơi muốn giữ bao nhiêu FPS, thiết bị đích hỗ trợ những tính năng nào và cảnh nào nặng nhất.

Ngân sách thời gian cho một khung hình được tính bằng:

```text
Frame budget (ms) = 1000 / FPS mục tiêu

30 FPS → khoảng 33,33 ms/khung hình
60 FPS → khoảng 16,67 ms/khung hình
90 FPS → khoảng 11,11 ms/khung hình
```

Đây là **giới hạn tổng thể** để đạt nhịp khung hình; không nên dùng hết ngân sách chỉ cho GPU. Cần dành khoảng dự phòng phù hợp cho dao động tải, CPU, streaming và nhiệt độ. Chẳng hạn, nếu đặt mục tiêu 60 FPS và dành khoảng 15% dự phòng thì có thể lấy mốc tham khảo khoảng `16,67 × 0,85 ≈ 14,17 ms` cho thời gian xử lý ở phần đang nghẽn; đây là **mục tiêu vận hành nội bộ**, không phải giới hạn bắt buộc của Unreal Engine.

Khi đọc `stat unit`, cần phân biệt:

- **Game**: thời gian xử lý game thread, thường liên quan logic gameplay, actor và các cập nhật.
- **Draw**: thời gian render thread chuẩn bị lệnh vẽ; cần kiểm tra số draw call và khối lượng công việc CPU.
- **GPU**: thời gian GPU xử lý khung hình, khi bộ đếm được nền tảng hỗ trợ.
- **Frame**: thời gian toàn khung; các phần CPU/GPU có thể chạy chồng lấp, vì vậy không cộng đơn giản các cột để tính Frame.

Ví dụ, ở cảnh đông hiệu ứng, `Game = 10 ms`, `Draw = 8 ms`, `GPU = 22 ms` cho thấy hướng điều tra đầu tiên thường là chi phí GPU. Nếu `Game = 26 ms` và `GPU = 12 ms` thì giảm độ phân giải có thể không giải quyết được nút thắt: cần kiểm tra gameplay, animation, physics và các tác vụ CPU.

### Bảng phân nhóm khởi điểm

Đây là **ma trận tham khảo để bắt đầu đo đạc**, không phải cam kết một loại thiết bị luôn chạy được cấu hình đó:

| Nhóm | Mục tiêu tham khảo | Hướng tổ chức chất lượng |
| --- | --- | --- |
| Mobile Entry | 30 FPS ổn định trên mẫu máy yếu nhất được hỗ trợ | Renderer/cấu hình mobile tương thích; hạn chế bóng động, hiệu ứng trong suốt, mật độ foliage và tỷ lệ render. |
| Mobile Mid | 30 hoặc 60 FPS tùy thể loại game và phép đo | Giữ ánh sáng chính, tăng mức chi tiết có chọn lọc; kiểm tra tình trạng nóng máy sau một phiên chơi dài. |
| Mobile High | 60 FPS nếu đạt được bền vững | Chọn lọc tăng shadow, effects, texture; vẫn phải xác nhận giới hạn nhiệt và bộ nhớ. |
| PC Low | Mức FPS tối thiểu đã công bố trên GPU tích hợp hoặc GPU rời cấp thấp | Giảm chất lượng GPU nặng, kiểm soát VRAM, bổ sung phương án fallback cho tính năng không hỗ trợ. |
| PC Mid | 60 FPS ở độ phân giải đích đã xác định | Cân bằng nhóm shadow, GI, reflection, texture và resolution scale. |
| PC High | 60 FPS hoặc mức mục tiêu sản phẩm | Dùng tính năng cao cấp khi phần cứng và driver đáp ứng; điều chỉnh độ phân giải/upscale theo phép đo. |
| Console / thiết bị cố định | FPS và chế độ Quality/Performance do dự án chọn | Tối ưu riêng từng SKU và yêu cầu nền tảng; không suy từ preset PC cùng tên. |

Để gán máy vào nhóm, nên kết hợp **GPU và RHI hỗ trợ, CPU, RAM/VRAM, độ phân giải, nhiệt độ và kết quả benchmark**. Chỉ dựa vào tên GPU hoặc dung lượng RAM rất dễ phân loại sai. Thiết bị di động đặc biệt cần đo hiệu năng **duy trì sau khi nóng**, không chỉ kết quả ở vài phút đầu.

## 3. Kiến trúc cấu hình: ai quyết định điều gì?

Một dự án nhiều nền tảng nên thiết lập trách nhiệm rõ ràng cho các lớp:

1. **Project Settings và thiết lập nền tảng:** xác định renderer, shader, tính năng chiếu sáng, cơ chế shadow và các tùy chọn cần cook/build. Những lựa chọn này có thể không đổi được chỉ bằng một nút “Low/High” lúc chạy.
2. **Scalability presets:** xác định “Low / Medium / High / Epic” tương ứng những CVar cụ thể. Đây là nơi định nghĩa chất lượng tương đối.
3. **Device Profiles:** xác định cấu hình khởi điểm hoặc giới hạn phần cứng cho thiết bị/nhóm thiết bị. Profile có quan hệ kế thừa, được chọn bởi cơ chế Device Profile Selector của nền tảng.
4. **User settings / logic runtime:** áp dụng lựa chọn của người chơi, lưu lại khi thích hợp và có thể thay đổi tỷ lệ render hoặc cài đặt được phép điều chỉnh.
5. **Asset scalability:** LOD, texture mip, material quality, static/dynamic lighting fallback, Niagara scalability, culling và instance density cần đi cùng preset; chỉ chỉnh `sg.*` thường chưa đủ.

**Tránh ghi một CVar ở nhiều lớp mà không xác định quyền ưu tiên.** Unreal có cơ chế ưu tiên nguồn cấu hình CVar; giá trị đặt bởi Device Profile có thể chặn giá trị muốn thay đổi qua scalability hoặc giao diện. Với điện thoại chỉ dùng preset tự động, profile có thể áp một mức cứng. Với PC có menu đồ họa, hãy để phần lựa chọn của người dùng sở hữu những thiết lập cần điều chỉnh; kiểm tra **giá trị CVar có hiệu lực** sau khi Apply, không chỉ kiểm tra giá trị hiển thị trên UI.

Ví dụ cách phân trách nhiệm:

| Thành phần | Quyết định hợp lý | Không nên kỳ vọng |
| --- | --- | --- |
| Renderer/platform settings | Hỗ trợ hay không hỗ trợ Lumen, Nanite, ray tracing, chế độ mobile | Một preset runtime sẽ tự bật tính năng không được build. |
| Scalability | Điều chỉnh shadow, reflection, GI, foliage, effects, post process… trong giới hạn tính năng có sẵn | Một giá trị hoạt động giống hệt trên mọi RHI. |
| Device Profile | Mặc định của nhóm thiết bị và các giới hạn cố định cho nền tảng | Profile tự động được chọn chỉ vì vừa đặt tên trong file INI. |
| Game User Settings | Lựa chọn đồ họa của người chơi và việc lưu áp dụng | Người dùng chắc chắn ghi đè được CVar có ưu tiên cấu hình cao hơn. |

## 4. Cấu hình preset bằng DefaultScalability.ini

Unreal Engine cung cấp các preset nền tảng; dự án có thể tùy biến bằng `Config/DefaultScalability.ini`. Tên section theo mẫu `[TênGroup@Mức]`; với các nhóm thông dụng, mức `0` đến `3` tương ứng Low đến Epic. Đoạn sau minh họa **phần override có chủ đích**, không phải toàn bộ cấu hình của engine:

~~~ini
; Config/DefaultScalability.ini
; Các giá trị mang tính minh họa, cần kiểm chứng bằng đúng renderer của dự án.

[ShadowQuality@0]
r.ShadowQuality=0

[ShadowQuality@1]
r.ShadowQuality=2

[ShadowQuality@2]
r.ShadowQuality=3

[ShadowQuality@3]
r.ShadowQuality=5

[FoliageQuality@0]
foliage.DensityScale=0.30
grass.DensityScale=0.30

[FoliageQuality@1]
foliage.DensityScale=0.60
grass.DensityScale=0.60

[FoliageQuality@2]
foliage.DensityScale=0.85
grass.DensityScale=0.85

[FoliageQuality@3]
foliage.DensityScale=1.00
grass.DensityScale=1.00
~~~

Các giá trị trong ví dụ chỉ minh họa **mức tăng dần**, cần tinh chỉnh theo asset và bản Unreal đang dùng. Với Virtual Shadow Maps, các CVar điều chỉnh shadow truyền thống không nhất thiết tương ứng trực tiếp với chất lượng/cost mong muốn; phải profile đường shadow thực sự đang hoạt động. Mật độ foliage cũng chỉ thay đổi ở các loại foliage/grass và thành phần đã hỗ trợ density scaling.

Có thể thử nhanh trong console của bản Development hoặc môi trường cho phép console:

~~~text
stat unit
stat gpu
sg.ShadowQuality 1
sg.FoliageQuality 0
sg.EffectsQuality 1
sg.ResolutionQuality 80
~~~

Những dòng `sg.*` là lệnh **đặt mức runtime để thử nghiệm**, không phải nội dung cho cùng một file INI. `stat gpu` hoặc các GPU counters có thể thiếu trên một số nền tảng/RHI; khi đó cần profiler phù hợp với thiết bị. Trên bản Shipping, đừng giả định người chơi có thể mở console hoặc dùng đầy đủ các lệnh đo.

Thử nghiệm có kiểm soát nên thay **một nhóm tại một thời điểm** và ghi lại Frame/Game/Draw/GPU, VRAM, nhiệt độ, chất lượng hình ảnh. Sau đó mới kết hợp các nhóm thành preset tổng thể, vì thay đổi đồng thời nhiều CVar sẽ khó biết yếu tố nào tạo khác biệt.

## 5. Phân phối mặc định theo Device Profile

Device Profiles có thể khai báo trong `Config/DefaultDeviceProfiles.ini`. Ví dụ sau tạo hai profile **tùy biến** kế thừa từ những profile Android tương ứng. Đây là ví dụ cấu trúc và điểm khởi đầu, không phải quy tắc tự động nhận diện thiết bị:

~~~ini
; Config/DefaultDeviceProfiles.ini
[ProjectAndroidLow DeviceProfile]
DeviceType=Android
BaseProfileName=Android_Low
+CVars=sg.ViewDistanceQuality=0
+CVars=sg.ShadowQuality=0
+CVars=sg.EffectsQuality=0
+CVars=sg.FoliageQuality=0
+CVars=sg.ResolutionQuality=70

[ProjectAndroidMid DeviceProfile]
DeviceType=Android
BaseProfileName=Android_Mid
+CVars=sg.ViewDistanceQuality=1
+CVars=sg.ShadowQuality=1
+CVars=sg.EffectsQuality=1
+CVars=sg.FoliageQuality=1
+CVars=sg.ResolutionQuality=85
~~~

Để hai profile `ProjectAndroidLow` và `ProjectAndroidMid` thực sự được dùng, cần thiết lập **quy tắc chọn profile** hoặc cơ chế chọn profile phù hợp với phiên bản Unreal và công cụ Android của dự án; tạo section mới **không** tự động chuyển máy vào nhóm đó. Các profile gốc như `Android_Low`/`Android_Mid` và cách chọn profile có thể thay đổi theo phiên bản engine. Sau khi build, phải xác nhận trên **thiết bị thật** rằng profile được chọn đúng, quan hệ kế thừa chính xác và những CVar mong muốn đã được áp dụng.

Ví dụ trên phù hợp để minh họa cách cố định preset **ở những thiết bị không có menu cho phép tự đổi toàn bộ chất lượng**. Nếu ứng dụng cho phép người dùng đổi `sg.ShadowQuality` hoặc `sg.ResolutionQuality`, cần thiết kế lại nơi đặt các CVar này và mức ưu tiên để người dùng có thể đổi thành công. Một thiết kế thực tế là dùng Device Profile cho **năng lực/cap cố định**, còn bộ preset có thể chọn được áp qua Game User Settings khi khởi chạy.

**Lưu ý về phần cứng di động:** render scale, giới hạn độ phân giải, texture pool và chất lượng shadow có thể khác nhau giữa Android và iOS. Không chép nguyên một bộ CVar cho mọi nền tảng nếu chưa kiểm tra biến được hỗ trợ và cách chúng hoạt động trên RHI đích.

## 6. Cho phép chọn mức chất lượng trong Blueprint và C++

Với trò chơi có menu đồ họa (thường là PC), luồng cơ bản trong Blueprint là:

1. Lấy `Get Game User Settings`.
2. Khi người chơi chọn mức, gọi `Set Overall Scalability Level` với `0` (Low), `1` (Medium), `2` (High) hoặc `3` (Epic).
3. Gọi `Apply Settings` để áp dụng; lưu lựa chọn bằng `Save Settings` nếu muốn duy trì sau khi mở lại game.
4. Cập nhật UI theo giá trị **đã áp dụng** và cung cấp nút khôi phục mặc định.

Ví dụ tương đương trong C++:

~~~cpp
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "Math/UnrealMathUtility.h"

void ApplyGraphicsPreset(int32 PresetLevel)
{
    if (!GEngine)
    {
        return;
    }

    UGameUserSettings* Settings = GEngine->GetGameUserSettings();
    if (!Settings)
    {
        return;
    }

    // Dành cho các mức Low, Medium, High, Epic.
    const int32 ClampedLevel = FMath::Clamp(PresetLevel, 0, 3);
    Settings->SetOverallScalabilityLevel(ClampedLevel);
    Settings->ApplySettings(false);
    Settings->SaveSettings();
}
~~~

Đây là đoạn mã minh họa đặt trong lớp/hàm C++ thích hợp của dự án, không phải một file nguồn hoàn chỉnh. Nó giả định game có quyền điều khiển các scalability groups tương ứng. Nếu Device Profile hoặc CVar khác có mức ưu tiên cao hơn, cần xử lý xung đột cấu hình trước khi dựa vào menu này.

Không nên tự động ghi đè lựa chọn của người chơi sau mỗi lần mở game. Nếu có chạy benchmark ở lần đầu, có thể dùng API `UGameUserSettings::RunHardwareBenchmark()` và `ApplyHardwareBenchmarkResults()` **khi phù hợp với nền tảng và sản phẩm**, rồi để người chơi xác nhận. Benchmark khởi tạo là điểm gợi ý ban đầu; kết quả vẫn phải được đối chiếu với cảnh nặng thực tế, FPS mục tiêu và thiết bị được hỗ trợ.

## 7. Điều chỉnh theo ánh sáng, vật liệu và hiệu ứng

Tổ chức quality tier hiệu quả nhất khi **mỗi nhóm chất lượng có một mục tiêu thị giác** thay vì chỉ giảm đều tất cả thông số.

### Ánh sáng và bóng đổ

- **Giữ tính dễ đọc của cảnh:** nguồn sáng đánh dấu lối đi, tương phản giữa nhân vật và môi trường, bóng giúp định hướng phải được ưu tiên.
- **Giảm chi phí đúng chỗ:** số đèn động, số đối tượng tạo bóng, shadow distance, độ phân giải bóng và phương pháp shadow phải được xét theo cảnh.
- **Tạo fallback có kiểm chứng:** trên nền tảng không hỗ trợ một phương pháp GI/RT, cân nhắc ánh sáng được bake, light probes hoặc phương pháp renderer phù hợp. Việc đổi pipeline thường đòi hỏi cấu hình/cook khác, không chỉ một `sg.*`.
- **Đánh giá qua camera gameplay:** cảnh nhìn đẹp ở ảnh tĩnh nhưng thiếu tương phản khi di chuyển nhanh vẫn là preset chưa đạt.

### Niagara, translucency và post process

- Niagara có **effect type, emitter/system scalability, significance/culling và budget** riêng. Preset `sg.EffectsQuality` không đảm bảo giảm đúng toàn bộ chi phí hạt nếu các Niagara System không được cấu hình tương ứng.
- Các hiệu ứng trong suốt và overdraw có thể trở thành điểm nghẽn khi combat có nhiều vụ nổ, khói, sương hoặc UI phủ màn hình.
- Các hiệu ứng bloom, depth of field, motion blur, ambient occlusion nên được đánh giá với tiêu chí rõ hình, dễ ngắm mục tiêu và tránh làm mất tín hiệu gameplay.

### Texture, LOD và bộ nhớ

- `sg.TextureQuality` liên quan chất lượng mip/streaming; nếu VRAM gần đầy, game có thể gặp hitch, tải texture trễ hoặc giảm độ sắc nét dù trung bình FPS còn cao.
- Thiết kế LOD, HLOD/culling và mip phù hợp trước khi cố “sửa” bằng một preset toàn cục.
- Dự phòng cho tình huống camera thay đổi nhanh, tải asset mới và mức sử dụng bộ nhớ tăng trong phiên chơi dài.

## 8. Quy trình xây dựng và kiểm thử preset

Một quy trình thực hành có thể lặp lại gồm sáu bước:

1. **Chọn mục tiêu:** lập danh sách thiết bị thật đại diện cho từng nhóm; chốt FPS, độ phân giải, thời lượng phiên chơi và các tính năng hình ảnh bắt buộc.
2. **Chọn cảnh kiểm thử:** tối thiểu có cảnh ngoài trời đông foliage, cảnh nhiều đèn/bóng động, cảnh nhiều Niagara/translucency và tình huống camera nhanh hoặc streaming liên tục.
3. **Lấy baseline:** chạy bản build Development/Profile trên thiết bị đích, đo `stat unit`, GPU profiling, bộ nhớ, hitch và kiểm tra vấn đề nhiệt. Dùng cùng cảnh, góc quay và quy trình để so sánh.
4. **Tối ưu nút thắt:** nếu GPU-bound, thử shadow, GI, reflection, effects, render scale; nếu CPU-bound, kiểm tra số actor/component, draw calls, tick, animation và logic trước.
5. **Đóng gói preset:** chuyển những giá trị đã đo vào scalability và profile; kiểm tra thứ tự áp dụng CVar và cách lưu lựa chọn người chơi.
6. **Xác nhận bản đóng gói:** test trên thiết bị thật sau khi cook/package, kiểm tra warm-up, streaming, phiên chơi dài, chuyển cảnh, thay đổi preset, khởi động lại và suy giảm hiệu năng do nhiệt.

Mẫu bảng ghi kết quả (điền số đo của dự án, không dùng số ví dụ làm chuẩn phần cứng):

| Thiết bị và bản build | Preset | Cảnh | FPS mục tiêu | Game / Draw / GPU (ms) | Bộ nhớ, nhiệt, hitch | Kết luận |
| --- | --- | --- | --- | --- | --- | --- |
| Máy A, build B | Low | Ngoài trời | 30 | Số đo thực tế | Số đo thực tế | Đạt / cần sửa |
| Máy A, build B | Low | Combat đông hiệu ứng | 30 | Số đo thực tế | Số đo thực tế | Đạt / cần sửa |
| Máy C, build D | High | Ngoài trời | 60 | Số đo thực tế | Số đo thực tế | Đạt / cần sửa |

Không đánh giá một preset chỉ bằng FPS trung bình. Cần xem sự ổn định qua thời gian, thời gian khung hình xấu, hitch do streaming, bộ nhớ, nhiệt độ và độ rõ của các chi tiết phục vụ gameplay. Số đo trong Editor/PIE chỉ hỗ trợ chẩn đoán sơ bộ; nghiệm thu cần thực hiện trên build và phần cứng đích.

## 9. Lỗi thường gặp và cách xác định nguyên nhân

| Triệu chứng | Khả năng cần kiểm tra | Hướng xử lý |
| --- | --- | --- |
| UI đổi High → Low nhưng FPS không đổi | Game đang CPU-bound; CVar bị ưu tiên bởi profile; GPU bị giới hạn FPS/VSync | Xem `stat unit`, giới hạn khung hình và giá trị CVar có hiệu lực. |
| Cài đặt Low vẫn có shadow rất nặng | Nhiều đèn động; Virtual Shadow Maps/renderer xử lý khác với giả định; nội dung cảnh chưa có fallback | Profile shadow pass và đèn thực tế, sửa setup ánh sáng hoặc asset. |
| Máy yếu bị mờ nhưng vẫn giật | Resolution scale quá thấp để cứu vấn đề CPU, overdraw, VRAM hoặc streaming | Phân tích Game/Draw/GPU, bộ nhớ và hitch; không chỉ tiếp tục hạ resolution. |
| Profile mới không được áp dụng | Chưa có quy tắc chọn profile; nhầm kế thừa hoặc cấu hình nền tảng | Kiểm tra profile thực tế được chọn trên thiết bị; xác nhận từng CVar. |
| Mức chất lượng trở lại mặc định sau khi mở game | Chưa lưu cài đặt, hoặc logic khởi động gán đè | Kiểm tra `Apply Settings`, `Save Settings` và trình tự load/đặt cấu hình. |
| Mới chơi mượt, chơi lâu bị giảm FPS | Thermal throttling, tích lũy memory, streaming hoặc tải scene tăng | Profile trong phiên kéo dài, quan sát nhiệt/bộ nhớ và hiệu năng duy trì. |
| Đổi `sg.EffectsQuality` nhưng hạt vẫn dày | Niagara System/Emitter chưa thiết lập scalability/culling phù hợp | Kiểm tra Niagara Effect Type và ngưỡng budget, significance của hệ thống. |

## 10. Bài thực hành: thiết kế preset cho hai nhóm máy

**Bối cảnh:** một game hành động Unreal Engine có khu rừng, đèn động ban đêm và nhiều hiệu ứng Niagara khi giao tranh. Nhóm phát triển cần hai mức ban đầu:

- **Mobile Mid:** mục tiêu 30 FPS ổn định trên một điện thoại đại diện; phiên kiểm tra dài 20 phút. Ở cảnh combat, đo thử `Game = 21 ms`, `Draw = 14 ms`, `GPU = 37 ms`.
- **PC Mid:** mục tiêu 60 FPS tại độ phân giải đích của sản phẩm. Ở cảnh rừng ban đêm, đo thử `Game = 10 ms`, `Draw = 8 ms`, `GPU = 21 ms`.

**Yêu cầu:**

1. Tính frame budget của cả hai nhóm và xác định hướng điều tra đầu tiên từ các số đo.
2. Đề xuất ba thay đổi có thể thử riêng lẻ cho mỗi nhóm, ưu tiên bảo vệ độ rõ của nhân vật và mục tiêu.
3. Nêu mỗi thay đổi thuộc lớp nào: scalability, Device Profile, asset/Niagara hay platform renderer.
4. Thiết kế hai kịch bản kiểm thử trước/sau với số liệu phải ghi lại; giải thích vì sao không thể kết luận chỉ từ FPS trong Editor.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- Mobile Mid có ngân sách khoảng **33,33 ms**, GPU **37 ms** đã vượt khoảng **3,67 ms**; thử giảm chi phí bóng động, translucency/Niagara và tỷ lệ render **từng yếu tố** một. Đồng thời đo thermal throttling khi chơi đủ 20 phút.
- PC Mid có ngân sách khoảng **16,67 ms**, GPU **21 ms** vượt khoảng **4,33 ms**; profile shadow/GI/reflection, rồi thử thay đổi một nhóm tương ứng và so sánh cùng một cảnh.
- Nếu một thay đổi được đặt cố định theo phân hạng máy, nó có thể thuộc Device Profile; nếu người dùng có thể chọn trong menu thì quyền điều khiển nên nằm ở lớp user settings/scalability. Việc giảm emitter Niagara hoặc thay đổi fallback ánh sáng có thể cần chỉnh asset và renderer.
- Số đo đạt yêu cầu khi thực hiện trên **build đóng gói, máy đại diện, điều kiện kiểm thử lặp lại được** và vẫn giữ các tín hiệu hình ảnh quan trọng trong gameplay.

</details>

## 11. Checklist trước khi chốt các mức chất lượng

- [ ] Có FPS, độ phân giải và danh sách thiết bị mục tiêu rõ ràng cho từng nhóm.
- [ ] Có bộ cảnh nặng đại diện và số đo GPU, CPU, bộ nhớ, hitch theo từng preset.
- [ ] Những tính năng như GI, shadow, Nanite/ray tracing tương thích renderer và bản build của từng nền tảng.
- [ ] Mỗi `sg.*` và CVar quan trọng có **một chủ sở hữu cấu hình rõ ràng**; không bị profile hoặc logic runtime vô tình ghi đè.
- [ ] Device Profile thực sự được chọn đúng trên thiết bị, kể cả profile tùy biến.
- [ ] Niagara, foliage, LOD, texture streaming và các asset fallback được kiểm chứng cùng preset.
- [ ] Lựa chọn đồ họa của người dùng áp dụng được và được lưu/khôi phục đúng.
- [ ] Đã test bản đóng gói trên máy thật, qua phiên chơi đủ dài để bộc lộ giới hạn nhiệt và bộ nhớ.

**Nguyên tắc cốt lõi:** tên “Low”, “High” hay “Epic” chỉ có ý nghĩa khi gắn với **điều kiện thiết bị, mục tiêu FPS, chất lượng gameplay cần giữ và số đo có thể lặp lại**. Tổ chức scalability tốt là một quy trình thiết kế và kiểm chứng theo ngân sách, không đơn thuần đặt tất cả console variable lên cùng một con số.
