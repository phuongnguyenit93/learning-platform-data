# Dùng Blend Space để chuyển động theo tốc độ và hướng

Trong Unreal Engine, nhân vật thường có nhiều Animation Sequence: đứng yên, đi bộ, chạy, bước ngang và lùi. Nếu chuyển thẳng từ clip này sang clip khác tại từng mốc tốc độ, chuyển động dễ bị giật. **Blend Space** giải quyết việc này bằng cách trộn các mẫu hoạt ảnh dựa trên một hoặc hai thông số liên tục, chẳng hạn **Speed** (tốc độ) và **Direction** (hướng di chuyển).

Bài học thuộc chương **Hoạt ảnh nhân vật**, tập trung vào locomotion (hoạt ảnh di chuyển) của một `Character` dùng `CharacterMovementComponent`. Bạn sẽ thiết lập Blend Space trong Unreal Editor, đưa dữ liệu vận tốc vào Animation Blueprint (AnimBP), kiểm thử và xử lý những lỗi phổ biến. Các bước áp dụng cho dự án Unreal Engine sử dụng **Blueprint**; phần cuối có ví dụ **C++** tương đương.

## 1. Mục tiêu và điều kiện chuẩn bị

Sau bài học, bạn có thể:

1. Phân biệt **Blend Space 1D** (theo tốc độ) và **Blend Space 2D** (theo tốc độ và hướng).
2. Bố trí Animation Sequence tại các tọa độ phù hợp trong Blend Graph.
3. Tính `Speed` và `Direction` từ vận tốc thực của nhân vật, cập nhật chúng trong AnimBP.
4. Kết nối Blend Space Player vào AnimGraph hoặc locomotion state trong State Machine.
5. Chẩn đoán nhân vật đi sai hướng, giật khi đổi hướng, trượt chân hoặc không đạt hoạt ảnh chạy.

**Chuẩn bị:** một Character có Skeletal Mesh, Animation Blueprint gắn với mesh, và các Animation Sequence tương thích cùng Skeleton (hoặc đã retarget đúng). Với ví dụ 1D, tối thiểu cần `Idle`, `Walk_F`, `Run_F`. Với ví dụ di chuyển 2D kiểu *strafe* (mặt vẫn hướng trước trong khi chân bước trái/phải/lùi), cần thêm những clip bước trái, phải, lùi ở ít nhất một mức tốc độ.

Các clip locomotion trong ví dụ là **in-place**: hoạt ảnh mô tả bước chân, còn `CharacterMovementComponent` quyết định vị trí nhân vật trong thế giới. Nếu dùng clip có **root motion**, cần thiết kế riêng cơ chế điều khiển chuyển vị và đồng bộ root motion; không tự động áp dụng cấu hình in-place bên dưới.

## 2. Blend Space hoạt động như thế nào?

Một Blend Space lưu những cặp **tọa độ đầu vào → Animation Sequence** (gọi là *sample*). Khi đầu vào nằm giữa các sample, Unreal Engine tính trọng số và trộn tư thế của các clip lân cận. Ví dụ:

- `Speed = 0`: đứng yên.
- `Speed = 200`: đi bộ.
- `Speed = 400`: thường là tư thế pha trộn giữa đi và chạy nếu sample đi đặt tại 200 và chạy đặt tại 600.
- `Speed = 600`: chạy.

Các số 200 và 600 ở đây chỉ là **giá trị thiết kế minh họa**, đơn vị cm/s; chúng không phải tốc độ mặc định bắt buộc của Unreal Engine. Khi triển khai, hãy chọn các mốc khớp với tốc độ di chuyển trong game và nhịp bước của clip thực tế.

| Loại asset | Đầu vào | Tình huống phù hợp |
| --- | --- | --- |
| **Blend Space 1D** | `Speed` | Nhân vật luôn quay mặt về hướng chạy, chỉ cần Idle → Walk → Run. |
| **Blend Space (2D)** | `Direction` và `Speed` | Nhân vật bước ngang, lùi, di chuyển chéo trong lúc giữ hướng nhìn, ví dụ TPS có ngắm bắn. |

Blend Space **trộn hoạt ảnh trong cùng một kiểu chuyển động**. State Machine vẫn hữu ích để quyết định khi nào dùng locomotion trên mặt đất, nhảy, rơi, hạ cánh hay các trạng thái khác. Đừng dùng Blend Space như cơ chế thay thế hoàn toàn State Machine.

## 3. Hiểu chính xác Speed và Direction

Hai biến này phải biểu diễn **cách nhân vật đang chuyển động**, không đơn thuần là phím người chơi đang nhấn:

| Biến | Cách tính | Miền giá trị thông dụng | Ý nghĩa |
| --- | --- | --- | --- |
| `Speed` | Độ dài vận tốc trên mặt phẳng XY: `VectorLengthXY(Velocity)` | `0..600` cm/s trong ví dụ | Tốc độ thực, đã phản ánh tăng/giảm tốc và va chạm. |
| `Direction` | `Calculate Direction(Velocity, ActorRotation)` | `-180..180` độ | Góc giữa vận tốc ngang và hướng trước của nhân vật. |

Theo quy ước của `Calculate Direction` khi dùng hướng xoay nhân vật làm `Base Rotation`:

| Direction | Nhân vật di chuyển so với hướng đang nhìn |
| ---: | --- |
| `0°` | Tiến thẳng |
| `+90°` | Sang phải |
| `-90°` | Sang trái |
| `+180°` hoặc `-180°` | Lùi thẳng |
| `+45°` | Chéo trước phải |

**Chú ý hệ tọa độ:** `Velocity` thường là vector trong world space; `Calculate Direction` nhận `Base Rotation` để quy đổi sang hướng tương đối. Với mẫu strafe, `GetActorRotation` là mốc tự nhiên nếu mesh và nhân vật cùng hướng. Nếu mesh có yaw offset so với Actor, hoặc hệ ngắm bắn tự xoay mesh, cần thống nhất mốc xoay theo thiết kế thực tế để tránh trộn clip trái/phải sai.

Khi `Speed` gần 0, hướng của vận tốc trở nên không đáng tin cậy. Có thể quy ước `Direction = 0` dưới ngưỡng nhỏ, ví dụ `5 cm/s`, để tránh đổi hướng liên tục khi nhân vật đứng yên.

## 4. Tạo Blend Space 1D: Idle → Walk → Run

**Bước 1 — Chuẩn bị các clip.** Đảm bảo `Idle`, `Walk_F`, `Run_F` đều dùng được với cùng Skeleton. Bật lặp cho các chu kỳ đi/chạy; kiểm tra tư thế chân đầu/cuối chu kỳ không tạo cú giật rõ rệt.

**Bước 2 — Tạo asset.** Trong Content Browser chọn **Add (+) → Animation → Blend Space 1D**, chọn Skeleton tương ứng, đặt tên, ví dụ `BS_Locomotion_1D`.

**Bước 3 — Khai báo trục.** Mở asset, trong **Asset Details → Axis Settings** đặt:

| Thuộc tính | Giá trị ví dụ |
| --- | --- |
| Axis Name | `Speed` |
| Minimum Axis Value | `0` |
| Maximum Axis Value | `600` |

**Bước 4 — Đặt sample.** Kéo các clip từ Asset Browser vào Blend Graph:

| Speed (cm/s) | Animation Sequence |
| ---: | --- |
| `0` | `Idle` |
| `200` | `Walk_F` |
| `600` | `Run_F` |

**Bước 5 — Xem trước.** Giữ **Ctrl** và di chuột trên Blend Graph để quan sát tư thế khi Speed thay đổi. Kiểm tra các mốc 0, 100, 200, 400, 600; ưu tiên chuyển động mượt và nhịp chân hợp lý trước khi đưa vào gameplay.

Trong một game chỉ có locomotion tiến thẳng, Blend Space 1D thường đã đủ. Nếu nhân vật hướng về phía vận tốc (thường dùng `Orient Rotation to Movement`), `Direction` khi di chuyển ổn định sẽ gần `0°`, nên bổ sung trục hướng chưa chắc mang lại lợi ích.

## 5. Tạo Blend Space 2D: kết hợp Speed và Direction

Với nhân vật strafe, thân nhân vật có thể nhìn về một hướng trong khi chạy sang bên hoặc lùi. Khi đó, chỉ dùng Speed sẽ làm nhân vật phát clip chạy tiến dù vận tốc đang hướng sang trái.

**Bước 1 — Tạo asset** loại **Blend Space** (loại thông thường có hai trục), ví dụ `BS_Locomotion_2D`, gắn với Skeleton đang dùng.

**Bước 2 — Đặt hai trục** trong Asset Details:

| Trục | Name | Min | Max |
| --- | --- | ---: | ---: |
| Horizontal Axis | `Direction` | `-180` | `180` |
| Vertical Axis | `Speed` | `0` | `600` |

**Bước 3 — Đặt sample** theo ví dụ sau. Mỗi ô là tên clip đặt tại tọa độ `(Direction, Speed)` tương ứng:

| Direction | Speed = 0 | Speed = 200 | Speed = 600 |
| ---: | --- | --- | --- |
| `-180°` | `Idle` | `Walk_B` | `Run_B` |
| `-90°` | `Idle` | `Walk_L` | `Run_L` |
| `0°` | `Idle` | `Walk_F` | `Run_F` |
| `+90°` | `Idle` | `Walk_R` | `Run_R` |
| `+180°` | `Idle` | `Walk_B` | `Run_B` |

Ký hiệu: `F` = forward, `B` = backward, `L` = left, `R` = right. Đây là **bố cục minh họa cho bộ clip đủ bốn hướng**; nếu dự án thiếu clip bước ngang hay chạy lùi, cần bổ sung/retarget clip hoặc thu hẹp thiết kế locomotion. Lặp `Idle` tại Speed = 0 ở nhiều góc giúp toàn bộ mép dưới của đồ thị cho ra tư thế đứng yên, kể cả khi input Direction còn giữ góc từ frame trước.

Hai biên `-180°` và `+180°` mô tả cùng hướng lùi, vì vậy phải dùng các clip/tư thế tương đồng ở cả hai đầu để tránh giật khi góc vượt qua biên. Nếu cấu hình Unreal Engine của bạn có tùy chọn **Wrap Input** trên trục Direction, có thể dùng cho trục góc tuần hoàn; vẫn phải kiểm tra chuyển tiếp `-179° ↔ +179°` trong preview. Cần cân nhắc lựa chọn **Use Grid** theo bố cục sample: chế độ mặc định thường dựa trên nội suy tam giác; các thiết lập wrap và chia lưới có thể ảnh hưởng kết quả, vì vậy hãy kiểm tra bằng mắt tại các vùng ranh giới.

**Bước 4 — Xem trước các trường hợp chính:**

| Input `(Direction, Speed)` | Kết quả mong đợi |
| --- | --- |
| `(0°, 0)` | Idle |
| `(0°, 200)` | Đi tiến |
| `(+90°, 200)` | Bước phải |
| `(-90°, 600)` | Chạy trái |
| `(+180°, 200)` | Đi lùi |
| `(+45°, 400)` | Nội suy giữa các sample chạy/đi ở vùng tiến-phải |

Muốn chuyển động chéo đẹp hơn, có thể thêm clip `Walk_FR`, `Walk_FL`, `Run_FR`, `Run_FL`… tại các góc `±45°`, `±135°` thích hợp. Số lượng sample nên dựa vào clip thực có và chất lượng hòa trộn, không phải cứ nhiều sample là tốt.

## 6. Đưa tham số vào Animation Blueprint

Mở Animation Blueprint của Skeletal Mesh đang được Character sử dụng. Trong **Event Graph**, tạo hai biến Float:

- `Speed` — tốc độ ngang thực tế, cm/s.
- `Direction` — góc di chuyển so với hướng trước của Character, độ.

Tại **Event Blueprint Update Animation**, xây luồng Blueprint sau:

```text
Event Blueprint Update Animation
    └─ Try Get Pawn Owner
         └─ Is Valid?
              ├─ Không: đặt Speed = 0, Direction = 0
              └─ Có:
                   ├─ Get Velocity
                   │    └─ Vector Length XY ──> Set Speed
                   └─ Calculate Direction
                        ├─ Velocity = Get Velocity
                        ├─ Base Rotation = Get Actor Rotation (Pawn Owner)
                        └─ Nếu Speed > 5: Set Direction = kết quả
                           Nếu Speed <= 5: Set Direction = 0
```

`Try Get Pawn Owner` có thể chưa hợp lệ ở một số thời điểm khởi tạo/preview, nên kiểm tra `Is Valid` trước khi truy cập. Nếu dùng `CharacterMovementComponent`, vận tốc của Character là nguồn dữ liệu trực tiếp phù hợp cho ví dụ này. Không thay vận tốc thực bằng độ mạnh của input `WASD` nếu mục tiêu là phản ánh pha tăng tốc, giảm tốc và bị chặn bởi va chạm.

Trong **AnimGraph**, kéo `BS_Locomotion_2D` từ Content Browser vào để tạo **Blendspace Player** và nối các biến:

```text
Speed ───────────────┐
                    ├─ BS_Locomotion_2D (Blendspace Player)
Direction ───────────┘              │
                                   └─ Output Animation Pose
```

Nếu có State Machine, đặt Blendspace Player vào trạng thái `Grounded/Locomotion`; trạng thái `InAir` có thể dùng `IsFalling` để xử lý nhảy/rơi. Đừng nối thẳng locomotion xuống Output Pose nếu AnimGraph hiện có các lớp khác như montage, aim offset, additive hay IK: hãy đưa nó vào vị trí locomotion được thiết kế sẵn trong graph.

**Kiểm tra điều khiển quay:** để thấy đủ bốn hướng trên Blend Space 2D, nhân vật cần có khả năng **strafe**. Ví dụ, với góc xoay thân ổn định theo hướng ngắm, bạn có thể tắt `Orient Rotation to Movement` trong Character Movement và điều khiển yaw theo hướng camera/controller theo cấu trúc nhân vật của dự án. Nếu nhân vật luôn tự xoay để đối diện vận tốc, bạn chủ yếu quan sát sample đi/chạy tiến — đó là hành vi đúng với cơ chế xoay hiện tại, không nhất thiết là lỗi Blend Space.

## 7. Ví dụ C++ tính tham số locomotion

Khi muốn tính `Speed` và `Direction` trong một lớp `UAnimInstance` tùy chỉnh, có thể triển khai tương đương Blueprint. Các đoạn sau minh họa phần cốt lõi; khi tích hợp, chỉnh tên lớp/module cho đúng dự án.

**`LocomotionAnimInstance.h`**

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "LocomotionAnimInstance.generated.h"

UCLASS()
class ULocomotionAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    float Speed = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    float Direction = 0.0f;

    virtual void NativeUpdateAnimation(float DeltaSeconds) override;
};
```

**`LocomotionAnimInstance.cpp`**

```cpp
#include "LocomotionAnimInstance.h"
#include "GameFramework/Character.h"
#include "KismetAnimationLibrary.h"

void ULocomotionAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeUpdateAnimation(DeltaSeconds);

    const ACharacter* Character = Cast<ACharacter>(TryGetPawnOwner());
    if (!IsValid(Character))
    {
        Speed = 0.0f;
        Direction = 0.0f;
        return;
    }

    const FVector Velocity = Character->GetVelocity();
    const FVector HorizontalVelocity(Velocity.X, Velocity.Y, 0.0f);
    Speed = HorizontalVelocity.Size(); // cm/s, bỏ thành phần vận tốc Z

    Direction = Speed > 5.0f
        ? UKismetAnimationLibrary::CalculateDirection(
              HorizontalVelocity, Character->GetActorRotation())
        : 0.0f;
}
```

Do `UKismetAnimationLibrary` thuộc module **`AnimGraphRuntime`**, hãy khai báo dependency tương ứng trong `*.Build.cs` của module chứa lớp này, ví dụ:

```csharp
PrivateDependencyModuleNames.AddRange(new string[] { "AnimGraphRuntime" });
```

Sau khi biên dịch, cấu hình Animation Blueprint kế thừa lớp AnimInstance này (hoặc thay đổi lớp cha phù hợp), rồi dùng hai biến được expose trong AnimGraph. Đây là hai phương án thực hiện cùng một ý tưởng: **Blueprint** tiện lắp ghép/kiểm tra nhanh; **C++** tiện dùng chung logic trong dự án có hệ thống animation lớn. Không cần tính trùng các giá trị trong cả Event Graph và C++.

## 8. Làm chuyển động mượt và ổn định hơn

### 8.1. Điều chỉnh nội suy có kiểm soát

Blend Space cho phép làm mượt thay đổi trục bằng các thuộc tính như **Smoothing Time** và **Smoothing Type**. Bắt đầu với cấu hình đơn giản và tăng thời gian làm mượt từ từ nếu input biến đổi quá gắt. Các tùy chọn nội suy trọng số sample như **Weight Speed** cũng có tác dụng làm mượt nhưng không nên bật đồng thời nhiều lớp smoothing khi chưa kiểm soát được độ trễ.

Hạn chế làm mượt hướng bằng cách nội suy Float trực tiếp qua ranh giới `-180°/+180°`: chuyển từ `+179°` sang `-179°` là đổi **2°** thực tế, nhưng nội suy số học thông thường có thể đi một vòng gần **358°**. Hãy dùng nội suy góc theo cung ngắn nhất hoặc cơ chế wrap phù hợp nếu phải xử lý hướng ở code.

### 8.2. Giảm trượt chân

Trượt chân xảy ra khi tốc độ nhân vật trong thế giới không tương ứng với nhịp chân của hoạt ảnh. Kiểm tra:

1. Clip `Walk` và `Run` có tốc độ bước tự nhiên tương ứng với mốc Speed đã đặt chưa.
2. Chu kỳ đặt chân trái/phải giữa các clip có cùng pha không; khi cần, sử dụng **Sync Group** và các **Sync Marker** thống nhất.
3. Play Rate có bị nhân quá cao hoặc quá thấp không.
4. Dự án có trộn nhầm hoạt ảnh root motion với locomotion in-place không.
5. Animation Blueprint có được cập nhật theo vận tốc thực ở thời điểm đang kiểm tra không.

### 8.3. Phân biệt hướng di chuyển và hướng ngắm

Với game TPS, `Direction` của locomotion biểu diễn **hướng vận tốc tương đối với nhân vật**, còn `Aim Offset` thường biểu diễn **hướng ngắm của phần thân trên**. Hai hệ thống có thể phối hợp nhưng không dùng chung một biến góc nếu chúng có mốc xoay, giới hạn và ý nghĩa khác nhau.

## 9. Kiểm thử trong Unreal Editor và xử lý lỗi

Khi Play In Editor, chọn đúng instance đang chạy trong phần **Debug Filter** của Animation Blueprint; quan sát `Speed`, `Direction` và tư thế đầu ra. Kiểm tra ít nhất các ca sau:

| Thao tác | Biến dự kiến | Kết quả cần thấy |
| --- | --- | --- |
| Thả toàn bộ phím, Character đứng yên | Speed gần `0` | Idle ổn định |
| Di chuyển thẳng về trước | Direction gần `0°` | Walk/Run forward theo Speed |
| Giữ hướng nhìn, bước trái | Direction gần `-90°` | Clip bước trái |
| Giữ hướng nhìn, bước phải | Direction gần `+90°` | Clip bước phải |
| Giữ hướng nhìn, bước lùi | Direction gần `±180°` | Clip bước lùi |
| Di chuyển chéo trước phải | Direction khoảng `+45°` | Blend giữa các clip lân cận |
| Tăng tốc, giảm tốc, đổi hướng | Speed/Direction biến thiên hợp lý | Chuyển động liên tục, không giật mạnh |

Những giá trị hướng trên giả định nhân vật **không tự xoay về hướng vận tốc** và hệ điều khiển dùng đúng mốc yaw như phần trước.

| Triệu chứng | Nguyên nhân thường gặp | Cách kiểm tra và khắc phục |
| --- | --- | --- |
| Nhấn A nhưng nhân vật phát bước phải | Trục Direction hoặc clip trái/phải đặt ngược; mốc Rotation không phù hợp | In `Direction` khi đi trái, kiểm tra clip tại `-90°`; xác minh yaw Actor/Mesh |
| Luôn phát hoạt ảnh chạy tiến | `Direction` luôn gần 0 do Character quay theo vận tốc | Kiểm tra cơ chế xoay; chỉ dùng 2D strafe khi điều khiển cho phép bước ngang |
| Không phát đủ sample Run | Speed thực không đạt tọa độ sample chạy | Đối chiếu `CharacterMovement.MaxWalkSpeed`, giá trị runtime và mốc Speed trong Blend Space |
| Trượt chân khi tăng tốc | Nhịp bước của clip và tốc độ dịch chuyển không khớp | Chỉnh sample speed, Play Rate và đồng bộ chu kỳ chân |
| Giật khi lùi hoặc đổi từ trái sang phải | Hai biên góc không tương thích, thiếu sample hoặc đổi hướng quá đột ngột | Kiểm tra sample tại `±180°`, wrap, smoothing và clip chuyển hướng |
| Tư thế đứng yên bất thường ở góc ngoài 0° | Thiếu Idle gần biên dưới của Blend Graph hoặc hướng còn giữ góc cũ | Đặt thêm Idle tại Speed = 0 và/hoặc reset Direction khi gần đứng yên |
| Preview đúng nhưng Play In Editor sai | AnimBP chưa gắn đúng mesh, owner không hợp lệ hoặc input không cập nhật | Kiểm tra Animation Mode/Anim Class, Debug Filter và `Is Valid(Try Get Pawn Owner)` |
| Phát clip nhưng tay/chân vặn bất thường | Skeleton hoặc retarget sai, clip không cùng cách đặt gốc/tư thế | Xác minh Skeleton, retarget setup và từng clip độc lập |

Khi đo hiệu năng, nhớ rằng thêm nhiều sample hoặc lớp animation có thể tăng công việc đánh giá pose; hãy dùng **Unreal Insights** hoặc công cụ profiling animation khi hệ thống đã đủ phức tạp, thay vì tối ưu sớm khi mới có vài clip locomotion.

## 10. Bài thực hành tự kiểm tra

**Yêu cầu:** dựng một Character có `BS_Locomotion_1D` và nâng cấp thành `BS_Locomotion_2D`. Dùng dữ liệu mẫu `Idle = 0`, `Walk = 200 cm/s`, `Run = 600 cm/s`; với 2D, dùng `Direction = -180..180°`. Đây là giả định của bài thực hành, hãy chỉnh lại khi dùng bộ clip thật.

1. Tạo 1D Blend Space, đặt ba sample và chụp/ghi lại tư thế tại Speed `0`, `200`, `400`, `600`.
2. Tạo 2D Blend Space, bố trí ít nhất bốn hướng ở mốc Speed `200` và dùng Idle ở Speed `0`; nếu có đủ clip, thêm bốn hướng ở `600`.
3. Kết nối hai tham số từ `Get Velocity` và `Calculate Direction` vào AnimGraph. Hiển thị giá trị Speed/Direction khi chạy thử.
4. Cho nhân vật di chuyển tiến, trái, phải, lùi, chéo; kiểm tra biên `-180°/+180°` và đoạn chuyển giữa đứng yên → đi → chạy.
5. Tìm một lỗi có thể quan sát được (ví dụ chạy chưa tới tốc độ mốc, hoặc bước trái/phải sai), ghi **giá trị đầu vào**, **tư thế quan sát**, **nguyên nhân** và **thay đổi đã thực hiện**.

**Tự đối chiếu:** bài làm đạt yêu cầu khi giá trị Speed phản ánh vận tốc ngang thực; Direction phản ánh hướng chuyển động tương đối với hướng nhân vật; đúng clip được chọn ở các điểm sample; các khoảng giữa sample trộn mượt; Idle ổn định; và các thiết lập quay của Character nhất quán với thiết kế strafe hay hướng chuyển động đã chọn.

## Tài liệu tham khảo

- Epic Games, [Blend Spaces](https://dev.epicgames.com/documentation/en-us/unreal-engine/blend-spaces-in-unreal-engine): loại Blend Space, Axis Settings, sample, smoothing, wrap và preview.
- Epic Games, [Blend Spaces in Animation Blueprints](https://dev.epicgames.com/documentation/en-us/unreal-engine/blend-spaces-in-animation-blueprints-in-unreal-engine): tạo và cấu hình Blendspace Player trong AnimGraph.
- Epic Games, [Calculate Direction — Blueprint API](https://dev.epicgames.com/documentation/en-us/unreal-engine/BlueprintAPI/Animation/Utilities/CalculateDirection): đầu vào Velocity/Base Rotation và góc trả về `[-180°, 180°]`.
- Epic Games, [`UKismetAnimationLibrary::CalculateDirection` — C++ API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/AnimGraphRuntime/UKismetAnimationLibrary/CalculateDirection): header, module và chữ ký hàm.
