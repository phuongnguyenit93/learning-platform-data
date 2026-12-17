# Phát tín hiệu bằng Anim Notify và tránh phụ thuộc nghiệp vụ khó kiểm soát

Trong Unreal Engine, một cú chạm chân, khoảnh khắc lưỡi kiếm đi qua mục tiêu hay thời điểm vũ khí được gắn vào tay thường cần xảy ra **đúng nhịp hoạt ảnh**. **Anim Notify** giúp đặt một tín hiệu tại thời điểm cụ thể của Animation Sequence hoặc Animation Montage. Tuy nhiên, nếu mỗi Notify tự trừ máu, sửa trạng thái nhiệm vụ, gọi RPC và cập nhật UI, logic gameplay sẽ bị phân tán trong các asset hoạt ảnh, khó kiểm tra và khó tái sử dụng.

Bài học này tập trung vào việc **phát tín hiệu từ hoạt ảnh, chuyển tín hiệu đến đúng hệ thống xử lý và giữ quyền quyết định nghiệp vụ ở gameplay**. Ví dụ áp dụng cho phát triển trò chơi bằng Unreal Engine 5 với **Blueprint và C++**, trong bối cảnh Actor, Component, Gameplay Framework, Animation Blueprint, Montage và hiệu ứng Niagara.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Anim Notify, Anim Notify State, Skeleton Notify và Montage Notify; chọn loại phù hợp với sự kiện tức thời hay khoảng thời gian.
2. Gắn Notify vào animation và nhận sự kiện qua Animation Blueprint, Blueprint Interface hoặc C++.
3. Thiết kế giao thức tín hiệu gọn, dùng Gameplay Tag để tránh Notify phụ thuộc trực tiếp vào nhân vật, Combat Component hoặc giao diện.
4. Phân tách phản hồi hình ảnh/âm thanh với thao tác gameplay có thẩm quyền, đặc biệt trong trò chơi mạng.
5. Xử lý trường hợp ngắt Montage, blend nhiều animation, mất hoặc lặp Notify, và kiểm thử được luồng tín hiệu.

## 1. Anim Notify thực sự làm gì?

Một **Anim Notify** là mốc sự kiện trên timeline của animation. Khi hệ thống animation cập nhật và đi qua mốc đó trong điều kiện Notify được phép kích hoạt, Unreal gọi xử lý Notify. Mốc này có thể được sử dụng để báo “bàn chân trái vừa đặt xuống đất” hoặc “đã đến khung hình kiểm tra trúng đòn”.

Ví dụ với một đòn chém dài 0,90 giây:

```text
Thời gian        0,00        0,23      0,42        0,66        0,90 s
Animation        |------------|---------|-----------|------------|
Vung kiếm        [ chuẩn bị   | vung kiếm          | hồi đòn    ]
Trail Niagara                 [ START ------------- END ]
HitCheck                                  ^
```

Khi tốc độ phát Montage đổi từ 1,0 sang 1,5, các mốc đi theo **thời gian của animation**. Cách đặt Notify vì vậy dễ bảo trì hơn một `Delay(0.42)` cố định trong Character Blueprint. Tuy nhiên, Notify vẫn là **tín hiệu phát sinh trong quá trình đánh giá animation**, không phải hàng đợi sự kiện nghiệp vụ có bảo đảm thực thi một lần duy nhất.

| Cơ chế | Khi nào dùng | Điều cần nhớ |
|---|---|---|
| **Skeleton Notify** | Một tín hiệu đặt tên, ví dụ `Footstep`, dùng lại trên nhiều animation của cùng skeleton | Có thể xử lý bằng sự kiện Notify trong Event Graph của Animation Blueprint; tên sự kiện cần nhất quán. |
| **Custom Anim Notify** (`UAnimNotify` hoặc Blueprint kế thừa `AnimNotify`) | Sự kiện tại một mốc, cần cấu hình thêm như `SignalTag`, socket hoặc loại bề mặt | Đối tượng Notify có thể được dùng chung khi animation chạy trên nhiều nhân vật; không giữ trạng thái riêng của từng nhân vật trong Notify. |
| **Anim Notify State** (`UAnimNotifyState`) | Một **khoảng thời gian**: bật/tắt vệt kiếm, cửa sổ hitbox, trạng thái có thể ngắt đòn | Có `Begin`, `Tick`, `End`; phải có đường dọn dẹp khi action bị hủy hoặc kết thúc bất thường. |
| **Montage Notify / Montage Notify Window** | Tín hiệu gắn với Montage, đặc biệt khi cần nhận callback từ node phát Montage | Kiểm tra đúng loại Notify và callback của node `Play Montage` đang sử dụng. |
| **Animation Curve** | Giá trị biến thiên liên tục, ví dụ độ mở bàn tay, alpha IK hoặc độ mờ hiệu ứng | Không thay thế tín hiệu nghiệp vụ chỉ diễn ra một lần. |
| **Sync Marker** | Đồng bộ pha phát giữa các animation | Dùng cho đồng bộ chuyển động, không phải điểm phát sự kiện gameplay tổng quát. |

Với Montage, một số Notify có tùy chọn **Queued** hoặc **Branching Point**. Branching Point được xử lý đồng bộ hơn tại vị trí phát Montage, hữu ích cho mốc đòi hỏi thứ tự chính xác trong luồng Montage nhưng có chi phí xử lý. Nó **không** biến Notify thành sự kiện mạng bảo đảm, cũng không thay thế kiểm tra trạng thái và thẩm quyền của gameplay.

## 2. Sai lầm dễ gặp: để Notify quyết định nghiệp vụ

Hãy xét một `AN_AttackHit` có chuỗi hành động sau:

```text
Anim Notify
  -> Get Player Character
  -> Cast to BP_Hero
  -> Get Enemy
  -> Apply Damage(30)
  -> Increase Quest Counter
  -> Update HUD
  -> Call Server RPC
```

Thiết kế này gặp nhiều vấn đề:

- Animation của NPC hoặc nhân vật khác không dùng lại được vì Notify phụ thuộc `BP_Hero`.
- Thay đổi sát thương hoặc quy tắc nhiệm vụ buộc phải tìm logic trong asset animation.
- Nếu hai animation cùng blend hoặc Notify được phát lại, mục tiêu có thể bị trừ máu hai lần.
- Chạy trên client không mặc nhiên khiến sát thương hợp lệ trên server; RPC phát từ animation còn có nguy cơ gọi thừa.
- Khi Montage bị ngắt hoặc mesh ngừng cập nhật, quy tắc gameplay có thể kẹt ở trạng thái đang tấn công.
- UI, nhiệm vụ và chiến đấu trở nên phụ thuộc vào chi tiết trình diễn của hoạt ảnh.

Thiết kế phù hợp hơn là để Notify trả lời một câu hỏi nhỏ: **“Trong hoạt ảnh vừa xuất hiện tín hiệu nào?”**. Thành phần gameplay nhận tín hiệu sẽ quyết định **“Trong trạng thái hiện tại, có được phép làm gì không?”**.

```mermaid
flowchart LR
    A["Animation Sequence / Montage"] --> B["Anim Notify / Notify State"]
    B --> C["SignalTag + SourceMesh"]
    C --> D["Interface / Signal Router"]
    D --> E["Audio, Niagara, Camera"]
    D --> F["Combat / Equipment Component"]
    F --> G["Kiểm tra trạng thái và quyền xử lý"]
```

Nguyên tắc phân công:

- **Animation** sở hữu *thời điểm* phát tín hiệu.
- **Notify** sở hữu *ý nghĩa tín hiệu* và dữ liệu trình diễn tối thiểu.
- **Interface hoặc router component** sở hữu *đường chuyển tín hiệu*.
- **Gameplay component / Ability** sở hữu *luật, trạng thái, xác thực và kết quả nghiệp vụ*.
- **Các presentation component** sở hữu *âm thanh, VFX và phản hồi hình ảnh*.

Không phải tất cả âm thanh và VFX đều phải đi qua router. Với hiệu ứng thuần trình diễn, đơn giản và độc lập, các Notify tích hợp sẵn như phát âm thanh hoặc Niagara có thể đủ. Router đặc biệt hữu ích khi nhiều loại nhân vật và nhiều hệ thống cùng cần phản hồi một tín hiệu có ý nghĩa chung.

## 3. Thiết kế hợp đồng tín hiệu

### 3.1. Ưu tiên định danh ổn định

Có thể dùng `FName` để bắt đầu nhanh, nhưng với dự án có nhiều hệ thống, **Gameplay Tag** giúp phân nhóm và kiểm tra tên nhất quán. Đăng ký tag tại **Project Settings → Gameplay Tags** (hoặc cấu hình tag của dự án).

Một bộ tag minh họa:

| Tag | Ý nghĩa | Bên tiêu thụ |
|---|---|---|
| `Anim.Cue.Footstep.Left` | Chân trái tiếp đất | Footstep Audio/VFX Component |
| `Anim.Cue.Footstep.Right` | Chân phải tiếp đất | Footstep Audio/VFX Component |
| `Anim.Cue.Weapon.Trail.Begin` | Bắt đầu vệt kiếm | Weapon VFX Component |
| `Anim.Cue.Weapon.Trail.End` | Kết thúc vệt kiếm | Weapon VFX Component |
| `Anim.Cue.Attack.HitCheck` | Đến mốc đề xuất kiểm tra trúng đòn | Combat Component / Ability |
| `Anim.Cue.Equipment.Attach` | Mốc trình diễn để gắn mô hình vũ khí | Equipment Component |

Tên `Anim.Cue.*` cố ý chỉ mô tả một **cue**. Chẳng hạn, `Anim.Cue.Attack.HitCheck` không đồng nghĩa “đã gây 30 sát thương”; việc tính trúng đòn phụ thuộc vào hành động tấn công đang chạy, vũ khí, mục tiêu, va chạm và quy tắc server.

### 3.2. Payload tối thiểu

Một giao diện chung có thể dùng chữ ký:

```text
ReceiveAnimSignal(
    SignalTag: GameplayTag,
    SourceMesh: SkeletalMeshComponent
)
```

- `SignalTag`: nhận diện sự kiện.
- `SourceMesh`: xác định mesh đã phát animation và từ đó tìm Actor sở hữu.
- Với hệ thống phức tạp, router có thể bổ sung **AttackInstanceId / AbilityHandle** từ *trạng thái gameplay hiện hành*, không lưu ID đang thay đổi vào asset Notify.
- Dữ liệu như lượng sát thương, mục tiêu, phần thưởng hoặc trạng thái nhiệm vụ phải được lấy từ hệ thống nghiệp vụ tương ứng.

Nếu cần tham số cấu hình cho từng lần Notify, có thể cho custom Notify chứa các thuộc tính như `SignalTag` hoặc `SocketName`, nhưng không giữ con trỏ tới “mục tiêu trúng đòn gần nhất” trong chính Notify.

## 4. Thực hành Blueprint: Notify chỉ phát tín hiệu

### Bước 1 — Tạo giao diện nhận

Tạo **Blueprint Interface** tên `BPI_AnimSignalReceiver` với hàm `ReceiveAnimSignal` có hai đầu vào:

- `SignalTag`: `Gameplay Tag`
- `SourceMesh`: `Skeletal Mesh Component` (Object Reference)

Interface mô tả khả năng nhận tín hiệu; nó không cần biết Actor cụ thể là nhân vật người chơi, NPC hay quái vật.

### Bước 2 — Tạo Notify phát tín hiệu

Tạo Blueprint Class, chọn lớp cha **AnimNotify**, đặt tên `BP_AN_EmitAnimSignal`. Thêm biến `SignalTag` kiểu `Gameplay Tag`, cho phép chỉnh sửa trên từng mốc Notify.

Trong override **Received Notify** (tên hiển thị và các pin tham số có thể khác theo phiên bản Unreal Engine):

```text
Received Notify(MeshComp, Animation, ...)
    -> Is Valid(MeshComp)?
    -> MeshComp.GetOwner
    -> Is Valid(Owner)?
    -> Does Implement Interface(BPI_AnimSignalReceiver)?
    -> ReceiveAnimSignal (Message)
         Target     = Owner
         SignalTag  = biến SignalTag của Notify
         SourceMesh = MeshComp
    -> Return true khi đã chuyển tín hiệu hợp lệ
```

Nếu owner không triển khai interface, bỏ qua an toàn; với dự án cần phát hiện lỗi cấu hình, log cảnh báo trong bản phát triển. Không `Cast To BP_PlayerCharacter`, không `Apply Damage` và không gọi UI từ Notify.

**Lưu ý:** Notify Blueprint/asset có thể được nhiều nhân vật sử dụng. Các biến khai báo trong lớp Notify nên là **cấu hình của mốc animation**, không phải biến theo dõi trạng thái hoạt ảnh của một Actor đang chơi.

### Bước 3 — Đặt mốc trên animation

1. Mở Animation Sequence chạy hoặc Animation Montage chém.
2. Trong vùng **Notifies**, thêm track nếu cần rồi chọn **Add Notify → BP_AN_EmitAnimSignal** (tên mục menu phụ thuộc lớp asset và phiên bản editor).
3. Tại nhịp đặt chân trái, đặt tag `Anim.Cue.Footstep.Left`; nhịp chân phải dùng `Anim.Cue.Footstep.Right`.
4. Trong Montage tấn công, đặt `Anim.Cue.Attack.HitCheck` ngay tại mốc tiếp xúc dự kiến, ví dụ khoảng 0,42 giây trong animation 0,90 giây.
5. Lưu asset, phát thử Montage và bật log tín hiệu trong môi trường PIE.

Không đặt `Delay` bổ sung để “đợi cho đúng khung hình”. Nếu thay animation hoặc play rate, hãy chỉnh mốc trên timeline cho đúng động tác mới.

### Bước 4 — Chuyển tiếp qua Actor/Component

Cho `BP_HeroCharacter` và các NPC cần dùng triển khai `BPI_AnimSignalReceiver`. Trong event `ReceiveAnimSignal`:

```text
BPI.ReceiveAnimSignal(SignalTag, SourceMesh)
    -> kiểm tra SourceMesh thuộc nhân vật nhận
    -> BPC_AnimSignalRouter.HandleSignal(SignalTag, SourceMesh)
        -> Anim.Cue.Footstep.*  => BPC_Footstep.HandleFootstep(...)
        -> Anim.Cue.Attack.*    => BPC_Combat.HandleAnimCue(...)
        -> Anim.Cue.Weapon.*    => BPC_WeaponFX.HandleAnimCue(...)
```

Router chỉ định tuyến và kiểm tra đầu vào. Nó không nên trở thành một Blueprint khổng lồ chứa mọi công thức damage, loot, UI và quest. Nếu hệ thống nhỏ, Actor có thể chuyển thẳng tới component tương ứng; router là lựa chọn kiến trúc khi số lượng tín hiệu tăng.

### Bước 5 — Xử lý footstep như hiệu ứng trình diễn

Trong `BPC_Footstep`, từ tag trái/phải chọn socket `foot_l` hoặc `foot_r`, lấy vị trí chân, **line trace** ngắn xuống mặt đất, đọc `Physical Material` nếu có và chọn Sound/Niagara tương ứng. Có thể tùy biến theo vận tốc, trạng thái đi/chạy, bề mặt và mức hiển thị.

Luồng này nên phục vụ phản hồi nghe/nhìn. Không gọi RPC lên server cho từng tiếng bước chân chỉ để phát âm thanh; chọn cách phát cục bộ cho các mesh đang được client mô phỏng và hiển thị, rồi kiểm tra thực tế với chế độ mạng của dự án.

## 5. Anim Notify State: quản lý khoảng thời gian

Đối với vệt kiếm hoặc khoảng thời gian cho phép kiểm tra va chạm, dùng **Anim Notify State** thay vì hai Notify rời rạc khó giữ đồng bộ khi chỉnh animation.

Tạo `BP_ANS_WeaponTrailWindow`, kế thừa `AnimNotifyState`:

```text
Received Notify Begin(MeshComp, Animation, TotalDuration, ...)
    -> EmitSignal(Anim.Cue.Weapon.Trail.Begin, MeshComp)

Received Notify Tick(MeshComp, Animation, FrameDeltaTime, ...)
    -> thường không cần xử lý

Received Notify End(MeshComp, Animation, ...)
    -> EmitSignal(Anim.Cue.Weapon.Trail.End, MeshComp)
```

Trong Weapon VFX Component:

- Khi **Begin**, kích hoạt Niagara/trail tương ứng của vũ khí hiện tại.
- Khi **End**, dừng emitter hoặc chuyển sang giai đoạn fade-out.
- Khi **Montage bị cancel, nhân vật chết, đổi vũ khí hoặc actor bị hủy**, chạy cùng hàm dọn dẹp `StopTrail()`.

Với *hit window*, Combat Component có thể mở/đóng cờ cho phép trace trong khoảng được báo. Tuy nhiên, **không được giả định mọi lần Begin đều chắc chắn có End** trong mọi đường đời của gameplay. Actor/Ability phải tự đóng cửa sổ khi hành động kết thúc hoặc bị ngắt.

Ví dụ trạng thái an toàn:

```text
CombatComponent:
    BeginAttack:
        tăng AttackInstanceId, đặt AttackState = Active
    OnHitWindowBegin:
        nếu đúng action hiện tại -> bHitWindowOpen = true
    OnHitWindowEnd:
        bHitWindowOpen = false
    OnMontageInterrupted / OnAttackCancelled / OnAttackFinished:
        bHitWindowOpen = false
        StopTrail()
        kết thúc action hiện tại
```

`NotifyTick` có thể chạy thường xuyên; tránh trace nặng, spawn Actor hay gọi RPC mỗi frame trong Notify State. Nếu thật sự cần trace liên tục, thực hiện trong Combat/Weapon Component với điều kiện bật/tắt rõ ràng và có giới hạn chi phí.

## 6. C++: một Notify dùng lại cho nhiều Actor

Dưới đây là mẫu triển khai C++ cho Unreal Engine 5. Ví dụ dùng `GameplayTags`; thêm module `GameplayTags` vào dependencies trong `*.Build.cs` của module game. Thay `YOURGAME_API` bằng macro export thực tế của module.

Tạo interface chung trong `AnimSignalReceiver.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Interface.h"
#include "GameplayTagContainer.h"
#include "AnimSignalReceiver.generated.h"

class USkeletalMeshComponent;

UINTERFACE(BlueprintType)
class YOURGAME_API UAnimSignalReceiver : public UInterface
{
    GENERATED_BODY()
};

class YOURGAME_API IAnimSignalReceiver
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintNativeEvent, BlueprintCallable, Category = "Animation Signals")
    void ReceiveAnimSignal(FGameplayTag SignalTag, USkeletalMeshComponent* SourceMesh);
};
```

Tạo `AnimNotify_EmitSignal.h`:

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimNotifies/AnimNotify.h"
#include "GameplayTagContainer.h"
#include "AnimNotify_EmitSignal.generated.h"

UCLASS(meta = (DisplayName = "Emit Animation Signal"))
class YOURGAME_API UAnimNotify_EmitSignal : public UAnimNotify
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Animation Signal")
    FGameplayTag SignalTag;

    virtual void Notify(
        USkeletalMeshComponent* MeshComp,
        UAnimSequenceBase* Animation,
        const FAnimNotifyEventReference& EventReference
    ) override;
};
```

Triển khai trong `AnimNotify_EmitSignal.cpp`:

```cpp
#include "AnimNotify_EmitSignal.h"

#include "AnimSignalReceiver.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Actor.h"

void UAnimNotify_EmitSignal::Notify(
    USkeletalMeshComponent* MeshComp,
    UAnimSequenceBase* Animation,
    const FAnimNotifyEventReference& EventReference)
{
    Super::Notify(MeshComp, Animation, EventReference);

    if (!IsValid(MeshComp) || !SignalTag.IsValid())
    {
        return;
    }

    AActor* Owner = MeshComp->GetOwner();
    if (IsValid(Owner) &&
        Owner->GetClass()->ImplementsInterface(UAnimSignalReceiver::StaticClass()))
    {
        IAnimSignalReceiver::Execute_ReceiveAnimSignal(
            Owner, SignalTag, MeshComp);
    }
}
```

**Giải thích:**

1. `SignalTag` được chỉnh trên mốc Notify trong animation; cùng một lớp Notify xử lý được nhiều loại tín hiệu.
2. `MeshComp->GetOwner()` tìm Actor thực sự đang phát animation. Notify không giả định đó là lớp Character nào.
3. `ImplementsInterface` và lời gọi `Execute_ReceiveAnimSignal(...)` cho phép Blueprint hoặc C++ triển khai bên nhận.
4. Hàm không lưu `CurrentTarget`, `bAttackActive` hoặc con trỏ Component vào biến thành viên của Notify.
5. Đối với dự án dùng phiên bản API khác, kiểm tra chữ ký `Notify`/`Received Notify` trong engine đang cài; các phiên bản UE có thể khác ở tham số `FAnimNotifyEventReference`.

Một Character C++ triển khai `IAnimSignalReceiver` có thể override `ReceiveAnimSignal_Implementation(...)` để **chuyển tiếp** tag vào Audio Component, Weapon FX Component hoặc Combat Component. Nếu tag là `Anim.Cue.Attack.HitCheck`, Combat Component phải xác minh action đang hoạt động, nguồn mesh hợp lệ, quyền server và danh sách mục tiêu đã trúng trong lần tấn công hiện tại **trước khi** gây sát thương.

Không nên đặt `FGameplayTag::RequestGameplayTag` cho từng frame trong Notify khi đã có property `SignalTag` được cấu hình từ asset. Với nhiều tín hiệu tiêu thụ trong C++, có thể cache/tag native được đăng ký theo quy ước của dự án.

## 7. Những ranh giới cần giữ trong Gameplay Framework và multiplayer

### 7.1. Tín hiệu hoạt ảnh không thay thế trạng thái gameplay

Một đòn tấn công thường có trạng thái nghiệp vụ như `Idle → Windup → Active → Recovery → Ended`. Gameplay Component/Ability quyết định liệu nhân vật đủ stamina, có bị stun, đã chết hay được quyền tấn công. Montage chỉ là phần thể hiện của hành động đã được chấp nhận.

Ví dụ: nếu `HitCheck` xuất hiện khi hành động đã bị hủy, Combat Component **bỏ qua**. Nếu gameplay phải bảo đảm có một lần kiểm tra sát thương, hãy dùng thời gian/state machine được server xác thực hoặc cơ chế Ability phù hợp làm nguồn quyết định, rồi dùng Notify để căn chỉnh trình diễn. Notify không đủ bảo đảm cho những thao tác không được phép bỏ sót như trả thưởng, thanh toán, cập nhật tiến trình nhiệm vụ hoặc ghi nhận kết quả trận đấu.

### 7.2. Tách quyền server và phản hồi client

| Loại xử lý | Nơi quyết định | Vai trò của Notify |
|---|---|---|
| Âm thanh bước chân, tia lửa, Niagara, vệt kiếm | Client đang hiển thị animation, theo chính sách cosmetic của game | Gợi ý đúng mốc để phát hiệu ứng |
| Kiểm tra trúng đòn, damage, tiêu hao tài nguyên, thay đổi trạng thái chiến đấu | **Server có thẩm quyền** | Có thể làm cue cho tiến trình attack trên server, với xác thực và đường dự phòng |
| Sát thương hiển thị, thanh máu, kết quả quest trên HUD | Client đọc **trạng thái gameplay đã được đồng bộ** | Không là nguồn dữ liệu nghiệp vụ cho UI |

**Anim Notify không tự động là RPC hay sự kiện replicated.** Một animation/Montage có thể đang chạy trên server, owning client và simulated proxy với cách cập nhật khác nhau. Không được suy ra rằng “Notify chạy ở client” nghĩa là server chắc chắn nhận cùng một sự kiện.

Nếu combat dùng Notifies để căn thời gian hitbox trên server, cần kiểm tra tick animation trên dedicated server, điều kiện LOD/visibility và khả năng Montage bị ngắt. Với va chạm có ảnh hưởng tới kết quả trận đấu, nên có trạng thái action và cơ chế đóng/mở đã được server quản lý, kể cả khi Notify không đến.

### 7.3. Chống lặp và thiếu Notify

Một tín hiệu có thể được quan sát nhiều lần ngoài dự kiến nếu nhiều animation cùng đóng góp, nhiều mesh phát hoạt ảnh, Montage bị phát lại hoặc có logic nghe sự kiện ở hai nơi. Ngược lại, tối ưu hóa cập nhật animation, điều kiện trigger, blend weight, LOD hay hành động bị hủy có thể làm một số tín hiệu không xuất hiện như mong đợi.

Áp dụng kiểm soát ở consumer:

- **Xác thực nguồn:** `SourceMesh` phải thuộc nhân vật/hành động phù hợp.
- **Xác thực trạng thái:** chỉ xử lý `HitCheck` khi `AttackState` cho phép.
- **Định danh lượt:** dùng `AttackInstanceId` từ Combat Component; không suy ra lượt chỉ từ tag.
- **Chống trúng lặp:** lưu tập mục tiêu đã trúng trong **lượt tấn công hiện tại** nếu thiết kế quy định mỗi mục tiêu chỉ trúng một lần; xóa khi bắt đầu lượt mới.
- **Dọn dẹp có điều kiện:** khi bị stun, chết, unpossess, đổi vũ khí, kết thúc hoặc ngắt Montage, phải đóng hit window và dừng VFX.
- **Phân biệt trường hợp cố ý lặp:** tiếng bước chân có thể phát nhiều lần trong animation loop; không áp dụng quy tắc “mỗi tag một lần” cho tất cả tín hiệu.

Chỉ chọn **Montage Branching Point** khi thực sự cần độ chính xác thứ tự xử lý trong Montage. Chuyển loại Notify này không loại bỏ nhu cầu kiểm soát lặp, thẩm quyền hoặc dọn dẹp trạng thái.

## 8. Gỡ lỗi và kiểm thử

Trong môi trường phát triển, router có thể ghi một log gọn:

```text
[AnimSignal] Actor=BP_Hero_0
Tag=Anim.Cue.Attack.HitCheck
Mesh=CharacterMesh
ActionId=17
Role=Authority
Accepted=true
```

Các trường giúp phân biệt “Notify không chạy”, “Notify đã chạy nhưng không có receiver” và “receiver đã nhận nhưng gameplay chủ động từ chối”. Khi debug, bật xem Notify track trong animation editor, kiểm tra Event Graph của AnimBP, cấu hình tag, animation đang phát, Montage slot, thời gian/blend và điều kiện trigger.

| Tình huống cần thử | Kết quả mong muốn |
|---|---|
| Chạy bình thường với notify hai chân | Âm thanh/vệt bụi trùng nhịp từng chân, đúng bên. |
| Phát cùng animation ở hai loại NPC | Dùng được cùng Notify mà không ép cast sang lớp nhân vật cụ thể. |
| Đổi Montage play rate 0,5× và 1,5× | Cue đi theo mốc trong animation, không trễ theo `Delay` cố định. |
| Blend hai animation cùng có footstep | Kiểm tra tín hiệu thừa và chính sách lọc theo trọng số/blend của dự án. |
| Hủy đòn tấn công giữa hit window | Hit window đóng, trail tắt, không gây thêm damage. |
| Nhận `HitCheck` khi không có active attack | Combat Component từ chối tín hiệu. |
| Tấn công trúng cùng mục tiêu nhiều lần trong một cửa sổ | Số lần trúng theo đúng quy tắc dedup của lượt tấn công. |
| PIE multiplayer: listen server và dedicated server với client | Damage chỉ do server quyết định; hiệu ứng trình diễn không bị phát trùng hoặc bị thiếu ngoài chính sách đã chọn. |
| Giảm FPS, tắt hiển thị mesh hoặc chỉnh tối ưu animation | Không kẹt trạng thái nghiệp vụ nếu Notify bị bỏ qua hoặc xử lý trễ. |
| Actor bị hủy, đổi vũ khí hoặc death trong Montage | Component dọn sạch trạng thái/FX và không truy cập tham chiếu không còn hợp lệ. |

Không cần gửi mọi log trong bản phát hành; dùng cờ debug hoặc log category phù hợp, tránh spam từ footstep và `NotifyTick`.

## 9. Bài thực hành tổng hợp

**Bối cảnh:** Nhân vật góc nhìn thứ ba có animation chạy và Montage chém 0,90 giây. Animation chạy có hai mốc tiếp đất. Montage chém có vệt Niagara trong đoạn khoảng 0,23–0,66 giây và mốc `HitCheck` tại khoảng 0,42 giây. Các mốc chỉ là dữ liệu minh họa; khi làm với asset thực, căn lại theo tư thế và thời điểm tiếp xúc.

**Yêu cầu triển khai:**

1. Tạo `BPI_AnimSignalReceiver`, `BP_AN_EmitAnimSignal` và `BPC_AnimSignalRouter`. Nhập các Gameplay Tag đã liệt kê ở phần 3.
2. Gắn hai Notify footstep vào animation chạy. Dùng `BPC_Footstep` phát âm thanh hoặc Niagara theo socket của chân tương ứng.
3. Gắn `BP_ANS_WeaponTrailWindow` vào Montage chém và gọi `StartTrail()`/`StopTrail()` trong Weapon FX Component.
4. Gắn `Anim.Cue.Attack.HitCheck` tại thời điểm vũ khí tiếp xúc dự kiến. Combat Component chỉ ghi nhận hoặc xử lý hit khi action hợp lệ; nếu có multiplayer, server quyết định sát thương.
5. Gắn nhánh dọn dẹp vào kết thúc/hủy Montage. Thử đổi play rate, ngắt Montage giữa lúc vung kiếm và phát đồng thời animation của hai NPC.

**Tự đối chiếu:**

- Một Notify cụ thể có dùng lại được cho hai Character Blueprint khác nhau mà không sửa lớp Notify không?
- Khi đổi thời gian `HitCheck`, có phải sửa công thức damage hoặc UI không?
- Nếu một cú chém bị hủy trước `Notify End`, vệt kiếm và cờ hitbox có được dọn sạch không?
- Nếu client tự tạo `HitCheck`, server có tự động gây damage không? **Không**: server vẫn cần xác thực action và quyền xử lý.
- Khi một mục tiêu đi qua hitbox nhiều lần, kết quả có tuân theo luật “một lần mỗi đòn” hoặc luật nhiều hit đã định nghĩa không?

## Ghi nhớ khi thiết kế

**Anim Notify là điểm nối thời gian giữa chuyển động và hệ thống khác, không phải nơi sở hữu luật nghiệp vụ.** Hãy truyền một tín hiệu có tên rõ ràng qua Interface hoặc Component; để Audio/Niagara xử lý phản hồi, Combat/Ability xử lý điều kiện chiến đấu và server giữ quyền quyết định trạng thái có ảnh hưởng đến gameplay. Dùng Notify State cho các khoảng thời gian, đồng thời luôn có đường dọn dẹp khi Montage bị ngắt. Cách tổ chức này giúp thay animation, tái sử dụng giữa nhiều nhân vật và gỡ lỗi tín hiệu mà không kéo theo những phụ thuộc khó kiểm soát.
