# Xây không gian có điều kiện sáng thay đổi mà thông tin gameplay vẫn dễ nhận biết

## 1. Mục tiêu và vấn đề thiết kế

Trong một trò chơi dựng bằng **Unreal Engine**, ánh sáng vừa mô tả thế giới, vừa dẫn mắt người chơi. Một hành lang có thể chuyển từ ban ngày sang hoàng hôn, rồi mất điện đột ngột; sự thay đổi ấy tạo cảm xúc và nhịp độ, nhưng không được khiến người chơi không còn nhìn thấy lối đi, mục tiêu tương tác hoặc dấu hiệu nguy hiểm.

Bài học thuộc chương **Ánh sáng và kết xuất**, trong phạm vi phát triển trò chơi bằng **Blueprint và C++**: tổ chức `Actor`/`Component` và Gameplay Framework, dựng màn chơi, phối hợp hiệu ứng Niagara và hoạt ảnh, kiểm thử, đo hiệu năng và chuẩn bị đóng gói cho nền tảng đích.

Sau bài này, người học có thể:

- Phân biệt **ánh sáng phục vụ bối cảnh** với **tín hiệu thị giác có ý nghĩa gameplay** và xác định thứ tự ưu tiên của từng loại.
- Thiết kế một màn chơi có nhiều trạng thái chiếu sáng với chuyển tiếp mượt, điều khiển bằng sự kiện trong Blueprint hoặc C++.
- Duy trì khả năng nhận biết **đường đi, vật tương tác, kẻ địch và vùng nguy hiểm** qua thay đổi độ sáng, màu, sương mù, hậu kỳ và hiệu ứng.
- Chọn giữa hệ thống chiếu sáng động, ánh sáng cục bộ, vật liệu phát sáng, âm thanh và giao diện; tránh phụ thuộc duy nhất vào một hiệu ứng.
- Kiểm thử bằng góc máy, điều kiện hiển thị, mức chất lượng và công cụ đo hiệu năng thực tế.

**Nguyên tắc cốt lõi:** người chơi có thể thấy không gian *tối hơn* mà vẫn hiểu *phải đi đâu, vật gì quan trọng, hiểm họa nằm ở đâu*. Độ tối nghệ thuật và độ rõ của thông tin có thể được điều chỉnh riêng.

## 2. Tình huống xuyên suốt: khu bảo trì mất điện

Giả sử xây một màn chơi `Map_MaintenanceFacility`: người chơi đi từ sân có ánh nắng vào hành lang, tìm một bảng điều khiển để mở cửa thoát hiểm. Khi máy phát hỏng, đèn chính tắt, đèn dẫn đường khẩn cấp bật lên, một chỗ rò rỉ hơi nóng trở thành vùng nguy hiểm.

Ba trạng thái của cùng một level:

| Trạng thái | Cảm nhận không gian | Thông tin gameplay phải còn rõ |
| --- | --- | --- |
| **Day** – đủ điện, ngoài trời sáng | Ánh sáng trời, vùng bóng hợp lý, đèn nội thất bình thường | Cửa ra, bảng điều khiển, hướng di chuyển, kẻ địch |
| **Dusk** – ánh sáng suy giảm | Màu môi trường ấm/lạnh hơn, bóng sâu hơn, đèn nội thất nổi bật | Viền và dáng của vật tương tác, vị trí địch, dấu chỉ đường |
| **Blackout** – mất điện | Nguồn sáng chính suy yếu hoặc tắt, đèn khẩn cấp nhấp nháy có kiểm soát | Lối thoát, nút tương tác, vùng hơi nóng; người chơi không nhầm chỗ đi được và chỗ nguy hiểm |

Để kiểm thử có cơ sở, nhóm đặt **mục tiêu thiết kế minh họa**, không phải ngưỡng áp dụng cho mọi trò chơi:

- Người chơi mới xác định được hướng đến cửa thoát trong khoảng **2–3 giây** ở mỗi trạng thái, khi quan sát từ các vị trí thử nghiệm đã định.
- Biểu tượng tương tác và cảnh báo không biến mất khi đi từ vùng sáng sang vùng tối; nếu bị vật cản che, có tín hiệu bổ sung hợp lý.
- Ánh sáng và VFX không làm khó việc nhận ra kẻ địch hoặc vật thể đang chuyển động.
- Chuyển cảnh diễn ra một lần theo sự kiện gameplay, không bật/tắt đèn liên tục mỗi frame.

Các mốc trên là **tiêu chí chấp nhận của bài tập**. Trò chơi kinh dị, giải đố hoặc mô phỏng có thể chọn tiêu chí khác, miễn việc mất thông tin là dụng ý thiết kế đã được kiểm thử.

## 3. Thiết kế phân cấp thông tin trước khi đặt đèn

Bắt đầu từ *những gì người chơi cần phân biệt*, rồi mới chọn ánh sáng và phong cách hình ảnh.

| Mức ưu tiên | Ví dụ | Biện pháp chính | Dấu hiệu dự phòng |
| --- | --- | --- | --- |
| **1 — An toàn/hành động tức thời** | Vùng sát thương, đòn tấn công, kẻ địch lao tới | Hình dáng và chuyển động dễ đọc, vùng sáng cục bộ, tín hiệu báo trước | Âm thanh không gian, hoạt ảnh cảnh báo, icon rõ |
| **2 — Mục tiêu tương tác** | Bảng điện, tay nắm cửa, vật nhặt được | Màu/vật liệu khác nền, đèn nhấn hoặc viền có điều kiện | Widget tương tác, âm thanh phản hồi |
| **3 — Điều hướng** | Cửa ra, cầu thang, đường đi hợp lệ | Ánh sáng dẫn hướng, nhịp sáng theo tuyến, mốc hình khối | Biển chỉ dẫn, vạch sàn, bản đồ hoặc HUD |
| **4 — Trang trí/không khí** | Ánh đèn đẹp, bụi, hơi nước, phản xạ | Màu, sương, Niagara, hậu kỳ | Không cần tranh độ nổi bật với mức 1–3 |

Một cảnh vẫn có thể bí ẩn: không nhất thiết chiếu sáng mọi góc. Điều cần giữ ổn định là **quan hệ thị giác** giữa thành phần quan trọng và nền xung quanh.

Xét một bảng điện màu đỏ trên tường đỏ. Thêm đèn đỏ chưa chắc tăng khả năng nhận ra; người chơi có thể chỉ thấy một vùng đỏ phẳng. Thay vào đó, bố trí mép sáng nhẹ phía sau, một tay gạt có hình dáng khác biệt và widget tương tác chỉ xuất hiện khi đủ gần.

### 3.1. Các yếu tố quyết định khả năng đọc

- **Chênh lệch độ sáng:** vật quan trọng phải tách khỏi nền trong điều kiện nhìn thực tế, kể cả sau khi màn hình chuyển sang tông xám.
- **Silhouette:** dáng vật thể hoặc nhân vật còn đọc được khi thiếu chi tiết vật liệu. Đèn viền chỉ là một cách hỗ trợ.
- **Màu sắc:** hỗ trợ phân loại, nhưng không là kênh duy nhất; một số người chơi khó phân biệt cặp đỏ/lục hoặc xanh/tím.
- **Chuyển động và thời điểm:** đèn nhấp nháy, animation, Niagara có thể kéo sự chú ý; dùng tiết chế để không che tín hiệu nguy hiểm.
- **Khoảng cách và góc máy:** icon rõ ở 2 m chưa chắc còn rõ ở 10 m, góc chéo hoặc sau vật chắn.
- **Phơi sáng và hậu kỳ:** cùng một nguồn sáng có thể trông khác hẳn khi camera điều chỉnh exposure, tonemapping, bloom hay đi qua vùng tương phản lớn.

Có thể phác tuyến nhìn đơn giản trước khi dựng:

```text
[Sân sáng] -> [Hành lang chuyển tối] -> [Bảng điều khiển] -> [Cửa thoát]
                  |                        |
             đèn dẫn sàn            đèn nhấn + icon
                  |
             vùng hơi nóng
          cảnh báo hình + âm
```

## 4. Tổ chức Actor và Component trong Unreal Engine

Một cách bố trí dễ duy trì là **tách người điều khiển trạng thái sáng khỏi những vật thể cần phát tín hiệu gameplay**.

| Actor/asset gợi ý | Trách nhiệm |
| --- | --- |
| `BP_LightingDirector` (`Actor`) | Giữ trạng thái Day/Dusk/Blackout, nội suy thay đổi, thông báo cho đối tượng liên quan |
| `DirectionalLight`, `SkyLight`, `ExponentialHeightFog` | Ánh sáng môi trường, phản hồi của bầu trời và khí quyển |
| `PostProcessVolume` | Exposure, color grading, bloom…; đặt `Infinite Extent (Unbound)` khi muốn áp dụng toàn màn, hoặc dùng volume cục bộ |
| `BP_EmergencyGuideLight` | Đèn hướng dẫn ở sàn/tường, có thể bật tắt theo trạng thái; nên dùng ít đèn có ý nghĩa |
| `BP_InteractablePanel` | `StaticMeshComponent`, `PointLightComponent` hoặc `SpotLightComponent`, widget/icon, logic tương tác |
| `BP_HazardSteam` | Niagara, vùng gây sát thương/cảnh báo, âm thanh và hình dạng dễ nhận ra |
| `BP_GameMode` hoặc hệ thống nhiệm vụ | Phát sự kiện gameplay như `OnGeneratorFailed`; điều kiện thắng/thua vẫn do hệ thống gameplay quản lý |

Chỉ giữ tham chiếu đến các Actor cần điều khiển; gán chúng bằng biến `Instance Editable`, Actor reference hoặc đăng ký ở `BeginPlay`. Tránh gọi `Get All Actors of Class` mỗi `Tick` để tìm lại đèn hay mục tiêu.

Một bảng điện thường gồm các Component sau:

```text
BP_InteractablePanel (Actor)
├── PanelMesh (StaticMeshComponent)
├── InteractionVolume (BoxCollision)
├── AccentLight (PointLightComponent)
├── InteractionWidget (WidgetComponent)
└── AudioCue (AudioComponent, nếu cần)
```

**Phân chia trách nhiệm:** `BP_LightingDirector` quyết định *đang ở trạng thái nào*; `BP_InteractablePanel` tự quyết định *làm sao vẫn được nhận biết* trong trạng thái đó. Cách này hạn chế việc một Blueprint lớn phải biết mọi chi tiết của màn chơi.

## 5. Lựa chọn hệ thống chiếu sáng và exposure

### 5.1. Ánh sáng động và gián tiếp

Trong Unreal Engine 5, **Lumen** có thể xử lý global illumination và reflections động khi được bật, hỗ trợ thay đổi thời gian trong ngày hoặc tắt đèn mà không cần bake lại lightmap cho từng trạng thái. Tuy nhiên, khả năng sử dụng và chất lượng phụ thuộc **phiên bản UE, nền tảng, RHI, cấu hình project và mức scalability**.

- **Directional Light**: nguồn sáng chính của mặt trời/mặt trăng; quyết định hướng bóng lớn.
- **Sky Light**: ánh sáng môi trường, lấp các vùng khuất; cấu hình capture/`Real Time Capture` cần kiểm chứng theo bầu trời, renderer và ngân sách.
- **Point/Spot/Rect Light**: nguồn sáng cục bộ nhằm dẫn mắt, chiếu vật thể hoặc tạo logic đèn khẩn cấp. Không cần để mọi đèn đều đổ bóng.
- **Emissive Material**: phần hình học trông như phát sáng. Emissive **không bảo đảm** chiếu sáng ổn định lên vật xung quanh trong mọi cấu hình, vì vậy một vật tương tác quan trọng có thể cần đèn thật hoặc tín hiệu giao diện.
- **Shadowing**: bóng giúp hiểu hình khối nhưng có thể che mục tiêu. Virtual Shadow Maps, shadow resolution và shadow casting cần được kiểm tra trên cấu hình đích.

Nếu project dùng giải pháp baked lighting hoặc nền tảng không chạy Lumen, hãy lên kế hoạch chuyển trạng thái bằng nguồn sáng động cần thiết và các dấu chỉ gameplay độc lập với GI; **đừng giả định Lumen luôn khả dụng**.

### 5.2. Exposure: nguyên nhân thường gặp của màn tối mà vẫn “sáng”

**Auto exposure** (eye adaptation) tự điều chỉnh camera theo độ sáng trung bình. Khi tắt nguồn sáng chính, camera có thể nâng exposure khiến hành lang mất điện lại sáng lên; khi đi ra sân, vật tương tác trong vùng tối có thể biến mất.

Quy trình gợi ý:

1. Đặt một `PostProcessVolume` bao phủ vùng thử nghiệm, hoặc bật `Infinite Extent (Unbound)` để kiểm soát toàn cảnh.
2. Chọn chủ đích **manual/fixed exposure** hoặc **auto exposure có giới hạn** cho level. Trong từng phiên bản UE, tên thuộc tính có thể là EV100 min/max hoặc biến thể tương đương.
3. Thiết lập mức sáng dựa trên **mẫu cảnh có cả vùng sáng lẫn tối**, tránh cân bằng theo một screenshot duy nhất.
4. Khi chuyển Day → Blackout, theo dõi cả **màu và độ rõ của vật tương tác**. Có thể giữ exposure ổn định hơn cho gameplay, trong khi ánh sáng trang trí vẫn biến đổi mạnh.
5. Dùng chế độ trực quan hóa HDR/Eye Adaptation nếu phiên bản UE hỗ trợ, sau đó **kiểm tra lại trong Play/Standalone** vì viewport editor có thể dùng thiết lập khác.

**Không nên sửa bằng cách tăng mọi light intensity**: làm vậy thường gây cháy vùng sáng, bloom quá mức, hoặc mất cảm giác tối. Hãy xác định vấn đề đến từ nguồn sáng, exposure hay cách tương phản tín hiệu gameplay.

### 5.3. Vật liệu, bloom, sương và Niagara

Một đèn báo có thể dùng `Material Instance Dynamic` với tham số `EmissionStrength` và `SignalColor`. Ở trạng thái Blackout, tăng độ nhận biết của đèn báo nhưng giới hạn bloom để chữ, icon và viền vật thể không bị nhòe.

**Exponential Height Fog** hoặc volumetric fog làm rõ chùm sáng nhưng cũng giảm tầm nhìn. Giữ dấu chỉ quan trọng nằm ngoài vùng mù hoặc bổ sung tín hiệu ở lớp khác. Với Niagara mô phỏng hơi nóng, đặt cảnh báo hình học/âm thanh trước khi người chơi đi vào vùng sát thương; hạt bụi hoặc khói không được che toàn bộ telegraph.

## 6. Xây bộ trạng thái ánh sáng theo dữ liệu

Nên định nghĩa `ELightingPhase` gồm `Day`, `Dusk` và `Blackout`. Mỗi trạng thái có một preset, thay vì rải các giá trị cố định trong từng nhánh Blueprint. Có thể lưu dưới `Data Asset`, `Data Table` hoặc `struct` do nhóm tự định nghĩa.

Bảng dưới là **ví dụ tham số tương đối** để bắt đầu thử nghiệm, **không phải thông số photometric chuẩn**. `SunMultiplier` và `FillMultiplier` nhân với intensity gốc đã hiệu chỉnh của từng light; giá trị thực cần được căn theo exposure và quy mô level.

| Thuộc tính mẫu | Day | Dusk | Blackout |
| --- | ---: | ---: | ---: |
| `SunMultiplier` | 1.00 | 0.25 | 0.00 |
| `FillMultiplier` | 1.00 | 0.55 | 0.20 |
| `RoomLightMultiplier` | 1.00 | 0.75 | 0.00 |
| `EmergencyGuideEnabled` | false | true | true |
| `InteractableCueEnabled` | true | true | true |
| `TransitionDuration` (giây) | 3.0 | 4.0 | 1.5 |

Lưu ý: bảng này không có nghĩa **Sky Light** phải luôn giảm về 0 khi mất điện. Bầu trời vẫn có thể chiếu sáng dù đèn trong tòa nhà tắt. Với hành lang không có cửa sổ, cần điều khiển hợp lý nguồn sáng bên trong hoặc cơ chế hỗ trợ mức sáng riêng, thay vì tắt sai toàn bộ bầu trời của level.

Luôn ưu tiên **khả năng phân biệt gameplay** hơn việc mô phỏng một công thức duy nhất. Nếu việc tăng đèn dẫn đường làm môi trường bớt tối, có thể giảm diện sáng bằng beam angle, attenuation radius hoặc bố trí thấp gần sàn.

## 7. Triển khai chuyển trạng thái bằng Blueprint

Tạo `BP_LightingDirector` từ `Actor`, đặt một instance trong level. Khai báo:

- `CurrentPhase` (`ELightingPhase`).
- `SunLight`, `SkyLight`, `GlobalPostProcess`: reference được gán ở Details; những reference chưa dùng có thể bỏ.
- `RoomLights`: mảng tham chiếu light/actor đèn nội thất.
- `EmergencyGuides`: mảng `BP_EmergencyGuideLight`.
- `TransitionDuration` và các giá trị start/target của light cần nội suy.
- `OnLightingPhaseChanged`: Event Dispatcher để báo các Actor liên quan.
- `UpdateLightingBlend(Alpha)`: hàm áp giá trị theo hệ số `Alpha` từ 0 đến 1.

Luồng sự kiện:

```text
BP_GameMode / BP_Generator
    OnGeneratorFailed (chỉ phát một lần)
            |
            v
BP_LightingDirector.SetLightingPhase(Blackout)
    |-- bỏ qua nếu phase không đổi
    |-- đọc intensity hiện tại làm giá trị bắt đầu
    |-- lấy preset Blackout làm đích
    |-- phát OnLightingPhaseChanged(Blackout)
    +-- Play Timeline (0 -> 1)
            |
            v
       UpdateLightingBlend(Alpha)
       |-- Lerp Sun/Room/Fill intensity
       |-- Lerp màu hoặc thông số hậu kỳ cần thiết
       +-- giữ đèn gameplay theo chính sách riêng
            |
            v
       Finished -> lưu phase đích
```

**Cách làm trong Blueprint:**

1. Tạo `Enum ELightingPhase` với ba giá trị; tạo `struct FLightingPreset` chứa các multiplier và cờ. Gán preset theo một bảng dữ liệu hoặc biến mặc định của Director.
2. Ở `BeginPlay`, xác nhận các reference hợp lệ bằng `Is Valid`; đọc và lưu intensity ban đầu của những đèn sẽ điều khiển. Không lấy intensity sau mỗi chuyển cảnh làm “gốc” mới, vì điều đó gây trôi độ sáng qua nhiều lần chuyển.
3. Tạo `Timeline` có một float track từ 0 đến 1. Ở chân `Update`, dùng `Lerp (Float)` cho intensity và `Lerp (Linear Color)` cho màu. Dùng giá trị **đang hiển thị** làm start khi có sự kiện mới chen ngang chuyển tiếp.
4. Ở `SetLightingPhase`, chặn lời gọi trùng và xử lý an toàn nếu Timeline đang chạy. Việc bật tín hiệu an toàn cho vùng nguy hiểm nên xảy ra **ngay khi điều kiện nguy hiểm có hiệu lực**; không buộc người chơi chờ hết fade.
5. Dùng Event Dispatcher gửi phase mới đến các actor tương tác, UI và Niagara. Chỉ gắn listener ở `BeginPlay`, tháo khi cần theo vòng đời Actor.
6. Chạy thử trong `Play In Editor`, sau đó thử `Standalone` hoặc packaged build với điều khiển nhân vật thật; kiểm tra chuyển trạng thái nhiều lần và khi người chơi đang đứng sát mục tiêu.

Nếu một đèn chỉ bật/tắt, có thể dùng `Set Visibility` hoặc `Set Intensity` một lần ở sự kiện thay vì tạo Timeline riêng. Đừng tạo một `Tick` ở mỗi bóng đèn chỉ để kiểm tra `CurrentPhase`.

### 7.1. Pseudocode điều phối

```text
SetLightingPhase(NewPhase):
    if NewPhase == CurrentPhase and not TransitionRunning:
        return

    CurrentPhase = NewPhase
    StartValues = ReadCurrentLightingValues()
    TargetValues = Presets[NewPhase]

    UpdateGameplayCuesImmediately(NewPhase)
    OnLightingPhaseChanged.Broadcast(NewPhase)
    StartTransition(StartValues, TargetValues)

OnTransitionUpdate(Alpha):
    SetSunIntensity(Lerp(StartSun, TargetSun, Alpha))
    SetRoomIntensity(Lerp(StartRoom, TargetRoom, Alpha))
    SetFillIntensity(Lerp(StartFill, TargetFill, Alpha))

OnTransitionFinished():
    ApplyExactTargetValues()
    TransitionRunning = false
```

Đây là **mô tả thuật toán** để nối node Blueprint, không phải API có sẵn tên `SetLightingPhase`. Trong project thực tế, cần tự tạo các function, enum và preset tương ứng.

## 8. C++: tách điều khiển gameplay khỏi chi tiết kết xuất

Trong dự án kết hợp Blueprint và C++, có thể giữ state machine và sự kiện ở C++, để designer nối thông số đèn bằng Blueprint. Ví dụ minh họa lõi chuyển intensity cho `DirectionalLight`:

```cpp
// LightingPhase.h (ví dụ enum do dự án tự tạo)
#pragma once
#include "CoreMinimal.h"
#include "LightingPhase.generated.h"

UENUM(BlueprintType)
enum class ELightingPhase : uint8
{
    Day,
    Dusk,
    Blackout
};
```

Trong một lớp `ALightingDirector` đã được khai báo với các biến tham chiếu `SunLight`, `BaseSunIntensity`, `StartSunIntensity`, `TargetSunIntensity`, `ElapsedSeconds`, `DurationSeconds` và `bTransitioning`, phần triển khai chuyển tiếp có thể là:

```cpp
// Trong .cpp của ALightingDirector
#include "Engine/DirectionalLight.h"
#include "Components/LightComponent.h"

void ALightingDirector::SetLightingPhase(ELightingPhase NewPhase)
{
    if (!IsValid(SunLight) || !SunLight->GetLightComponent())
    {
        return;
    }

    const float Multiplier =
        (NewPhase == ELightingPhase::Day) ? 1.0f :
        (NewPhase == ELightingPhase::Dusk) ? 0.25f : 0.0f;

    StartSunIntensity = SunLight->GetLightComponent()->Intensity;
    TargetSunIntensity = BaseSunIntensity * Multiplier;
    ElapsedSeconds = 0.0f;
    bTransitioning = true;

    // Thông báo phase để Blueprint bật cue tương tác, cảnh báo,
    // đèn khẩn cấp ngay khi luật gameplay thay đổi.
    OnLightingPhaseChanged(NewPhase);
}

void ALightingDirector::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (!bTransitioning || !IsValid(SunLight))
    {
        return;
    }

    ElapsedSeconds += DeltaSeconds;
    const float Alpha = FMath::Clamp(
        ElapsedSeconds / FMath::Max(DurationSeconds, 0.01f),
        0.0f, 1.0f);

    const float Intensity = FMath::Lerp(
        StartSunIntensity, TargetSunIntensity, Alpha);
    SunLight->GetLightComponent()->SetIntensity(Intensity);

    if (Alpha >= 1.0f)
    {
        bTransitioning = false;
    }
}
```

Đoạn này **minh họa phần phương thức**, không phải hai file C++ hoàn chỉnh để sao chép trực tiếp. Cần khai báo `UCLASS`/`UPROPERTY`/`UFUNCTION`, cài `PrimaryActorTick.bCanEverTick = true`, lấy `BaseSunIntensity` từ light ở `BeginPlay`, khai báo sự kiện `OnLightingPhaseChanged` (ví dụ `BlueprintImplementableEvent`), và cấu hình reference/preset trong project. Trong phiên bản tối ưu, chỉ bật Tick khi chuyển tiếp hoặc dùng Timer/Timeline; kiểm tra tính năng và API đúng phiên bản Unreal Engine đang sử dụng.

**Quan trọng:** code trên mới nội suy ánh sáng mặt trời. Không điều khiển cue an toàn bằng cách “suy đoán” ánh sáng từ intensity mặt trời. Cue cần lắng nghe **sự kiện gameplay/state** riêng để luôn đồng bộ với thời điểm nguy hiểm bắt đầu.

## 9. Giữ vật thể quan trọng đọc được ở từng trạng thái

### 9.1. Bảng điều khiển tương tác

Trong `BP_InteractablePanel`:

- Tạo material instance có vùng sáng nhỏ hoặc màu nhấn; tại `BeginPlay` dùng `Create Dynamic Material Instance` để thay đổi `EmissionStrength` trên instance, tránh sửa material asset dùng chung.
- Gắn một `PointLightComponent` hoặc `SpotLightComponent` nhẹ nếu cần đọc khối trong vùng tối; chỉ bật shadow casting khi thật sự cần.
- Khi người chơi đến gần và có line-of-sight phù hợp, hiện `WidgetComponent` hoặc prompt UMG. Prompt nên có biểu tượng/hình dạng và chữ, không chỉ đổi màu.
- Khi bảng chưa thể sử dụng, thay biểu tượng và phản hồi âm thanh/animation; không để màu đèn duy nhất giải thích trạng thái khóa/mở.

### 9.2. Đường đi và cửa thoát

Đặt đèn dẫn đường thành **chuỗi mốc có nhịp**: dọc theo chân tường, mép cầu thang và trước cửa, sao cho hướng được nhận ra khi rẽ góc. Có thể dùng strip material emissive thay vì hàng chục dynamic lights cùng đổ bóng. Cửa thoát giữ silhouette rõ qua tất cả phase; tránh trùng màu và giá trị sáng với tường phía sau.

Nếu level cố ý tạo ngã rẽ khó, phải phân biệt “thử thách tìm đường” với “không thấy được geometry”. Người chơi có thể phải suy luận từ biển chỉ dẫn, nhưng không nên chết vì một mép sàn không hiển thị.

### 9.3. Kẻ địch và cảnh báo nguy hiểm

- Kiểm tra silhouette khi kẻ địch đứng trước nền tối **và** nền sáng; rim light hoặc accent có thể đi kèm chuyển động/âm thanh.
- Với Niagara hơi nóng, tạo vùng báo trước bằng decal, mesh, đèn cảnh báo hoặc animation có hình dạng rõ. Chỉ kích hoạt damage sau khoảng báo trước phù hợp thiết kế.
- Đừng để bloom, motion blur, depth of field hoặc volumetric fog xóa telegraph. Nếu hiệu ứng chỉ đẹp khi che mất tín hiệu gameplay, cần điều chỉnh hiệu ứng.

### 9.4. Giao diện và tiếp cận

HUD, UMG và prompt tương tác nằm trên lớp hiển thị khác với scene: hãy thử cả nền sáng lẫn tối, chọn viền chữ/nền đệm khi cần. Với **chữ giao diện thông thường**, có thể lấy mức tương phản tối thiểu khoảng **4,5:1** của WCAG làm mục tiêu tham khảo; với chữ lớn, **3:1** thường là mốc tương ứng. Đây là tiêu chí tham chiếu cho **nội dung UI**, không phải quy chuẩn bắt mọi bề mặt 3D phải đạt một tỷ lệ tương phản cố định.

Thử mô phỏng suy giảm nhận biết màu và ảnh grayscale; mỗi tương tác quan trọng vẫn cần được hiểu từ **chữ, biểu tượng, hình dáng hoặc nhịp chuyển động**, ngay cả khi người chơi không phân biệt được hai màu dùng để mã hóa trạng thái.

## 10. Quy trình dựng và hiệu chỉnh trong Editor

Một quy trình hiệu quả là điều chỉnh theo thứ tự sau:

1. **Blockout level:** xây đường đi, cửa, bảng điện, điểm phát sinh nguy hiểm; dùng vật liệu cơ bản để đánh giá silhouette.
2. **Khóa mục tiêu gameplay:** đánh dấu các điểm nhìn thực tế (sau cửa, góc hành lang, tầm thấp/cao của camera) và kiểm tra có nhìn thấy đối tượng quan trọng không.
3. **Thiết lập chiếu sáng nền:** chỉnh ánh sáng trời, sky light, đèn nội thất và chế độ exposure. Đảm bảo Day đã đọc được trước khi thêm các phase.
4. **Tạo preset Dusk/Blackout:** chỉnh các nguồn sáng phục vụ không khí; giữ hoặc thêm cue cục bộ ở vị trí cần thiết.
5. **Nối sự kiện gameplay:** máy phát hỏng → đổi phase → bật đèn khẩn cấp, cảnh báo hơi nóng, prompt hướng dẫn.
6. **Thêm vật liệu và hiệu ứng:** emissive, Niagara, fog, post process; đánh giá lại độ rõ sau mỗi nhóm thay đổi.
7. **Chạy bằng camera nhân vật:** quay nhanh, đi qua ngưỡng sáng/tối, lùi xa vật tương tác, nhìn chéo, thử nhiều độ phân giải.
8. **Profile và tối ưu:** đo GPU/CPU trong từng phase và khoảnh khắc chuyển tiếp, rồi kiểm chứng lại khả năng nhận biết sau tối ưu.

Gợi ý sử dụng tính năng hiển thị của Editor như `Lit`, `Unlit`, `Lighting Only`, `Detail Lighting`, visualization cho exposure/HDR hoặc buffer khi cần. Tên menu có thể khác giữa các phiên bản; mỗi chế độ giúp trả lời câu hỏi riêng, còn **chất lượng nhận biết cuối cùng phải xem ở hình ảnh gameplay đã qua hậu kỳ**.

## 11. Tối ưu hiệu năng mà không làm mất tín hiệu

Ánh sáng động, bóng, volumetric fog, reflection và VFX có giá đáng kể trên GPU; thay đổi tùy loại nền tảng. Không phải nguồn sáng nào cũng cần cast shadow, bán kính lớn hay cập nhật liên tục.

| Triệu chứng | Cách kiểm tra | Điều chỉnh ưu tiên |
| --- | --- | --- |
| GPU tăng mạnh khi bật Blackout | `stat gpu`, GPU Profiler/`ProfileGPU`; so sánh bật/tắt nhóm emergency light | Giảm số light chồng vùng ảnh hưởng, bán kính, shadow casting; thay dải đèn phụ bằng emissive |
| Chuyển cảnh giật | `stat unit`, Unreal Insights; kiểm tra spike đồng thời | Tránh `RecaptureSky` hàng loạt, spawn nhiều Niagara/Actor hoặc thay nhiều asset trong cùng frame |
| Ánh sáng nhiễu/nhấp nháy | Quan sát các mức scalability, renderer và camera chuyển động | Giảm nguồn sáng nhỏ quá dày; kiểm tra giới hạn Lumen, shadow và anti-aliasing phù hợp |
| Mất đường dẫn trên máy cấu hình thấp | Thử scalability thấp, packaged build | Giữ cue không phụ thuộc dynamic GI/phản xạ chất lượng cao; dùng mesh, emissive, widget hoặc icon |
| Vùng sáng bị cháy, vật tương tác mờ | Kiểm tra exposure, bloom và tonemapping | Giảm bloom/intensity cục bộ, dùng tương phản hình dạng, bổ sung nền cho chữ |

Nên đo ít nhất ba góc: Day thường, Blackout với toàn bộ cảnh báo hoạt động, và **đúng lúc chuyển trạng thái**. Các lệnh `stat unit`, `stat gpu` hoặc `ProfileGPU` hữu ích để định vị chi phí; điều kiện khả dụng phụ thuộc cấu hình build và nền tảng.

Không đưa ra kết luận chỉ từ số FPS trong Editor. Hãy đo trên **thiết bị đích** hoặc cấu hình đại diện, cùng độ phân giải, scalability và camera/đường di chuyển. Một phương án nhẹ hơn nhưng làm mất dấu hiệu nguy hiểm là phương án chưa đạt yêu cầu.

## 12. Ma trận kiểm thử độ nhận biết

Dựng một test level hoặc dùng checkpoint trong màn chính. Với mỗi trạng thái Day, Dusk, Blackout, kiểm thử:

| Bài kiểm thử | Cách tiến hành | Đạt khi |
| --- | --- | --- |
| **Phân biệt đường đi** | Đứng ở cửa vào, không sử dụng minimap trong lượt đầu | Nhận ra hướng tới cửa, không nhầm vùng cấm là lối đi |
| **Nhận ra tương tác** | Đi từ vùng sáng vào hành lang tối, đến bảng điện ở hai góc máy | Vật và prompt còn đọc được; trạng thái tương tác rõ |
| **Nhận ra nguy hiểm** | Quan sát vùng hơi nóng lúc báo trước rồi khi đang gây sát thương | Hình/âm cảnh báo xuất hiện kịp thời, không bị VFX che |
| **Chuyển phase giữa hành động** | Đang chạy, nhìn kẻ địch, hoặc đứng cạnh bảng điện khi mất điện | Không mất điều khiển, không mất dấu hiệu an toàn |
| **Giá trị sáng và màu** | Chụp screenshot thường và grayscale; thử tùy chọn màu nếu có | Các mục tiêu vẫn phân biệt được bằng hơn một kênh |
| **Chất lượng thấp và cao** | Chạy trên ít nhất hai mức scalability và tỷ lệ màn hình khác nhau | Cơ chế nhận biết chính không phụ thuộc tùy chọn đồ họa |
| **Hiệu năng** | Đo đứng yên, di chuyển và đúng lúc chuyển phase | Không có spike vượt ngân sách dự án; gameplay vẫn phản hồi |

Tạo một checklist ngắn cho mỗi vị trí camera: **nhìn thấy đường đi? nhận ra vật tương tác? nhận ra cảnh báo? chuyển trạng thái có gây mất thông tin tạm thời?** Ghi cả kết quả thất bại, hình chụp và điều kiện tái hiện.

Nếu có người chơi thử, hỏi họ *“Bạn nghĩ điểm tương tác là gì, nguy hiểm nằm ở đâu, sẽ đi hướng nào?”* trước khi tiết lộ đáp án. Đây là kiểm tra tính dễ nhận biết thực tế, thay vì chỉ hỏi cảnh có đẹp hay không.

## 13. Lỗi thường gặp và cách sửa

**Lỗi 1 — Tắt toàn bộ ánh sáng khi mất điện.** Người chơi không thấy cả vật thể cần sửa máy phát. Sửa bằng cách phân loại light theo mục đích, giữ nguồn sáng gameplay có lý do trong bối cảnh như đèn khẩn cấp, màn hình bảng điện, đèn pin hoặc dấu chỉ phản quang.

**Lỗi 2 — Chỉ dùng màu để truyền thông tin.** Đèn đỏ/bật, đèn lục/tắt có thể khó phân biệt hoặc bị color grading thay đổi. Sửa bằng hình dạng icon, trạng thái animation, chữ và âm thanh.

**Lỗi 3 — Bloom/emissive quá mạnh.** Tâm điểm phát sáng nhưng vật thể mất cạnh, chữ nhoè. Sửa bằng giảm vùng phát sáng, điều chỉnh bloom và thêm chi tiết hình học tương phản.

**Lỗi 4 — Auto exposure vô tình phá trạng thái.** Mất điện nhưng toàn màn sáng lên sau vài giây. Sửa bằng hiệu chỉnh phạm vi exposure theo camera, từng khu vực, và kiểm thử đúng nhịp chuyển.

**Lỗi 5 — Logic đèn gắn chặt với điều kiện thắng/thua.** Một thay đổi art làm tương tác không dùng được. Sửa bằng cách cho **GameMode/gameplay system** sở hữu luật chơi và phát sự kiện; Actor chiếu sáng chỉ phản hồi trình bày.

**Lỗi 6 — Đẹp trong viewport nhưng lỗi trên thiết bị thật.** Niagara, bóng hoặc GI mất ở quality thấp. Sửa bằng dữ liệu kiểm thử nhiều mức scalability, giữ cue dự phòng không lệ thuộc tính năng đắt tiền, kiểm tra packaged build.

**Lỗi 7 — Mỗi frame tìm lại tất cả light.** Gây tốn CPU và khó tìm lỗi. Sửa bằng reference lưu sẵn, Event Dispatcher, Timeline hoặc cập nhật theo sự kiện.

## 14. Bài thực hành: ba trạng thái, một tuyến gameplay

**Đề bài.** Trên một level nhỏ có sân, hành lang, bảng điều khiển, cửa thoát và một vùng nguy hiểm, hãy tạo các trạng thái Day, Dusk, Blackout. Người chơi phải tiếp tục định hướng và nhận biết tín hiệu quan trọng khi máy phát ngừng hoạt động.

Yêu cầu sản phẩm:

1. Tạo `ELightingPhase`, `BP_LightingDirector` và ít nhất hai preset ánh sáng khác biệt rõ ràng. Chuyển sang Blackout bằng sự kiện gameplay, có một chuyển tiếp được điều khiển thay vì bật/tắt tùy tiện mỗi frame.
2. Tạo một `BP_InteractablePanel` với mesh, nguồn sáng hoặc emissive được hiệu chỉnh, và prompt/cue dự phòng. Bảng vẫn nhận ra được ở mọi phase.
3. Dùng chuỗi mốc chỉ đường đến cửa và một vùng nguy hiểm có báo trước (Niagara là tùy chọn); kiểm tra bằng góc máy nhân vật.
4. Hiệu chỉnh exposure, bloom, fog để không che điểm quan trọng; chụp tối thiểu một ảnh mỗi phase ở cùng góc máy và thêm ảnh grayscale khi cần.
5. Chạy bảng kiểm ở mục 12 trên ít nhất hai mức scalability. Đo chi phí cảnh có/không bật đèn khẩn cấp và ghi lại cách tối ưu.

**Sản phẩm nộp để tự kiểm:** sơ đồ các Actor/Component; bảng preset; đồ thị hoặc mô tả sự kiện chuyển phase; 3 ảnh màn hình cùng góc; bảng kết quả nhận biết và performance; giải thích một thay đổi giúp gameplay rõ hơn mà vẫn giữ được không khí.

### Gợi ý tự đối chiếu

- Khi Blackout bắt đầu, người chơi có nhận ra **lối thoát, bảng điện và vùng nguy hiểm** mà không cần tác giả chỉ tay không?
- Đèn chỉ đường có giúp định hướng từ nhiều góc camera, kể cả khi vài mốc bị khuất không?
- Nếu tắt bloom hoặc giảm chất lượng Lumen/shadow, thông tin gameplay có còn rõ không?
- Khi chuyển Blackout → Day → Blackout nhiều lần, intensity và cue có khớp preset hay bị trôi/nhấp nháy?
- Nếu đứng ngay cạnh nguồn sáng mạnh rồi quay vào vùng tối, exposure có làm mục tiêu mất đọc trong vài giây không?
- Số GPU/CPU đo được có phù hợp ngân sách của nền tảng phát hành không?

## 15. Ghi nhớ khi áp dụng cho dự án thật

Không có một bộ intensity, màu hoặc exposure đúng cho mọi level. **Thứ phải bất biến là khả năng đọc luật chơi và tín hiệu quan trọng**, còn ánh sáng môi trường được phép biến đổi theo thời tiết, thời gian và diễn biến truyện.

Về kỹ thuật, hãy để Gameplay Framework quyết định **khi nào** trạng thái thay đổi; `LightingDirector` và các Actor/Component quyết định **cách thể hiện**; Niagara, vật liệu và UI bổ sung tín hiệu; công cụ profiling cùng kiểm thử người chơi xác nhận **mức độ rõ ràng và chi phí thực tế**. Khi đóng gói cho nền tảng đích, kiểm tra lại hiệu quả sau khi scalability và renderer đã thay đổi.
