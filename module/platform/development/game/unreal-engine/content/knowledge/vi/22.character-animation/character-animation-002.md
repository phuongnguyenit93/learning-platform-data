# Tạo Animation Blueprint và truyền dữ liệu từ trạng thái nhân vật

## 1. Bài toán và kết quả cần đạt

Trong Unreal Engine, nhân vật có thể **đang chạy về mặt gameplay** nhưng Skeletal Mesh vẫn phát hoạt ảnh đứng yên nếu hệ thống hoạt ảnh không nhận được vận tốc và trạng thái di chuyển. Ngược lại, nếu Animation Blueprint (AnimBP) tự quyết định toàn bộ luật di chuyển, logic gameplay và hoạt ảnh sẽ dễ lệch nhau.

Bài học này sử dụng một nhân vật `Character` điều khiển bằng Blueprint hoặc C++, nhận dữ liệu từ `CharacterMovementComponent`, rồi đưa dữ liệu vào **Animation Blueprint → State Machine → Blend Space/Animation Sequence**. Sau khi thực hành, bạn có thể:

- Tạo AnimBP cho đúng Skeleton và gán nó cho Skeletal Mesh của nhân vật.
- Lấy `GroundSpeed`, `bIsInAir` và một trạng thái gameplay như `bIsAiming` từ nhân vật một cách an toàn.
- Dùng các biến đó điều khiển chuyển trạng thái đứng/chạy/nhảy và phối trộn hoạt ảnh.
- Nhận biết điểm khác nhau giữa cập nhật trên game thread, cập nhật hoạt ảnh an toàn cho nhiều luồng và dữ liệu cần đồng bộ khi chơi mạng.
- Kiểm tra lỗi AnimBP không nhận chủ sở hữu, state không chuyển và hoạt ảnh không khớp chuyển động.

**Phạm vi ví dụ:** Unreal Engine 5, nhân vật kế thừa `ACharacter` (ví dụ `BP_PlayerCharacter`), có `SkeletalMeshComponent`, `CharacterMovementComponent` và các animation asset tương thích với cùng Skeleton. Tên asset trong bài chỉ là tên minh họa; bạn có thể dùng animation có sẵn từ dự án hoặc bộ mẫu của Unreal.

## 2. Luồng dữ liệu giữa gameplay và hoạt ảnh

Gameplay Framework chịu trách nhiệm quyết định nhân vật được di chuyển, nhảy, ngắm hay ngồi. AnimBP **đọc trạng thái đã có** để chọn pose phù hợp; nó không nên trở thành nơi xử lý input, tính sát thương hoặc quyết định luật gameplay.

```mermaid
flowchart LR
    I["Input / AI / gameplay"] --> C["BP_PlayerCharacter"]
    C --> M["CharacterMovementComponent"]
    C --> A["Trạng thái gameplay: bIsAiming, Gait..."]
    M --> E["AnimBP: đọc Velocity, IsFalling"]
    A --> E
    E --> V["Biến hoạt ảnh: GroundSpeed, bIsInAir, bIsAiming"]
    V --> G["AnimGraph: State Machine / Blend Space"]
    G --> P["Pose hiển thị trên Skeletal Mesh"]
```

Ba vai trò chính:

| Thành phần | Dữ liệu/trách nhiệm | Ví dụ |
| --- | --- | --- |
| `BP_PlayerCharacter` / lớp `ACharacter` | Trạng thái gameplay và hành động hợp lệ | `bIsAiming`, `DesiredGait`, yêu cầu nhảy |
| `CharacterMovementComponent` | Kết quả mô phỏng di chuyển | `Velocity`, `IsFalling()`, `CurrentAcceleration` |
| `ABP_PlayerCharacter` / `AnimInstance` | Chuyển trạng thái gameplay thành thông số chọn pose | `GroundSpeed`, `bIsInAir`, trọng số Blend Space |

**Phân biệt ý định và thực tế:** nhấn nút nhảy không đồng nghĩa nhân vật đang ở trên không; `IsFalling()` phản ánh trạng thái của movement component. Tương tự, nhấn chạy không đảm bảo `Velocity` có độ lớn lớn khi nhân vật bị chặn bởi tường. Hoạt ảnh chuyển động thường cần phản ánh **kết quả di chuyển**, còn hoạt ảnh tư thế như ngắm có thể phản ánh **trạng thái gameplay**.

## 3. Chuẩn bị nhân vật và animation asset

Giả sử dự án có:

- `BP_PlayerCharacter`: Blueprint kế thừa `Character`; phần `Mesh` chứa Skeletal Mesh của nhân vật.
- `Idle`, `Walk`, `Run`, `JumpLoop`: các Animation Sequence dùng chung Skeleton với `Mesh`. Nếu thiếu `JumpLoop`, có thể tạm dùng một animation nhảy phù hợp hoặc bổ sung sau.
- `BS_Locomotion`: **Blend Space 1D** sử dụng trục `Speed`, từ `0` đến `600` (đơn vị Unreal mặc định: cm/s). Đặt `Idle` ở `0`, `Walk` gần `180`, `Run` gần `600`. Điều chỉnh mốc theo tốc độ thực tế và các clip bạn có.

Trong Content Browser, tạo `Animation > Animation Blueprint`, chọn đúng Skeleton của nhân vật, đặt tên `ABP_PlayerCharacter`. Mở `BP_PlayerCharacter`, chọn component `Mesh`, đặt **Animation Mode = Use Animation Blueprint** và **Anim Class = ABP_PlayerCharacter**. Nếu gán AnimBP lên một Mesh dùng Skeleton không tương thích, pose có thể không chạy hoặc asset không chọn được.

> Mốc `180` và `600` là giá trị thực hành, không phải tốc độ cố định của mọi nhân vật. Đối chiếu `CharacterMovement.Max Walk Speed` và chuyển động thực tế khi chỉnh Blend Space để tránh trượt chân.

## 4. Tạo biến và lấy dữ liệu từ Character trong AnimBP

### 4.1. Khai báo biến

Trong `ABP_PlayerCharacter`, tạo các biến:

| Biến | Kiểu | Nguồn | Mục đích |
| --- | --- | --- | --- |
| `CharacterRef` | `BP_PlayerCharacter Object Reference` | `Try Get Pawn Owner` → `Cast To BP_PlayerCharacter` | Cache chủ sở hữu để truy cập trạng thái riêng của nhân vật |
| `GroundSpeed` | `Float` | Độ dài vận tốc trên mặt phẳng XY | Điều khiển `BS_Locomotion` |
| `bIsInAir` | `Boolean` | `CharacterMovement → Is Falling` | Chuyển giữa locomotion và pose trên không |
| `bIsAiming` | `Boolean` | Biến gameplay trên `BP_PlayerCharacter` | Chọn tư thế/nhánh ngắm (phần mở rộng) |

Đặt mặc định `GroundSpeed = 0`, các cờ `false`. Nếu chỉ muốn hoạt ảnh chạy/nhảy, bạn có thể bắt đầu với hai biến `GroundSpeed` và `bIsInAir`; `bIsAiming` minh họa cách **truyền một trạng thái gameplay tùy biến**.

### 4.2. Lấy tham chiếu tới nhân vật

Trong **Event Graph** của AnimBP:

```text
Event Blueprint Initialize Animation
    → Try Get Pawn Owner
    → Cast To BP_PlayerCharacter
    → Set CharacterRef
```

`Try Get Pawn Owner` trả về Pawn đang sở hữu Skeletal Mesh của AnimBP. Nếu Skeletal Mesh nằm trên một `Actor` không kế thừa `Pawn`, dùng `Get Owning Actor` và ép kiểu sang đúng lớp thay vì cố ép kiểu Pawn. Tại thời điểm khởi tạo hoặc trong preview của editor, owner có thể chưa hợp lệ; vì vậy **không được giả định Cast luôn thành công**.

`CharacterRef` giúp tránh phải Cast liên tục mỗi frame. Trong lúc cập nhật, nếu tham chiếu chưa tồn tại hoặc đã không còn hợp lệ (ví dụ đổi Pawn lúc respawn), hãy thử lấy owner lại.

### 4.3. Cập nhật tốc độ và trạng thái mỗi frame

Đấu node theo logic sau trong **Event Blueprint Update Animation** (tên chân thời gian thường hiển thị `Delta Time X`):

```text
Event Blueprint Update Animation (Delta Time X)
    → Is Valid(CharacterRef)?
        False:
            Try Get Pawn Owner
            → Cast To BP_PlayerCharacter
            → Set CharacterRef
    → Is Valid(CharacterRef)?
        True:
            CharacterRef → Get Velocity
                → Vector Length XY → Set GroundSpeed
            CharacterRef → Get Character Movement
                → Is Falling → Set bIsInAir
            CharacterRef → Get bIsAiming
                → Set bIsAiming
        False:
            Set GroundSpeed = 0
            Set bIsInAir = false
            Set bIsAiming = false
```

`Vector Length XY` tính độ lớn vận tốc ngang mà không cộng thành phần `Z`; nếu dùng `Vector Length` cả ba trục, nhân vật rơi thẳng đứng có thể bị hiểu nhầm là đang chạy rất nhanh. Khi vào state trên không, `bIsInAir` sẽ quyết định pose nhảy/rơi.

Để dùng `bIsAiming`, trong `BP_PlayerCharacter` cần có biến Boolean tương ứng và logic thay đổi nó khi gameplay bắt đầu/kết thúc ngắm. AnimBP chỉ **đọc** biến này. Trong dự án C++, trạng thái tương ứng có thể là thuộc tính/getter của lớp `ACharacter` tùy biến.

Có thể mở rộng bằng `CurrentAcceleration` để phân biệt đang chủ động tăng tốc hay trôi theo quán tính; đừng thay thế `GroundSpeed` bằng độ lớn gia tốc vì hai đại lượng mang ý nghĩa khác nhau. Với nhân vật có đi lùi hoặc strafe, Blend Space 2D có thể dùng `GroundSpeed` và hướng di chuyển tương đối với hướng nhìn; với bài tập đi/chạy tiến, Blend Space 1D là đủ.

### 4.4. Hai cách truyền dữ liệu và cách lựa chọn

**AnimBP chủ động đọc (pull)** là cách phù hợp cho dữ liệu thay đổi liên tục: vận tốc, đang rơi, hướng di chuyển. Nó lấy trạng thái mới mỗi lần AnimBP cập nhật. Hầu hết bước thực hành ở trên dùng cách này.

**Character chủ động thông báo (push)** phù hợp với một số sự kiện hiếm, ví dụ nhân vật gọi `Montage Play` trên AnimInstance khi đòn đánh đã được gameplay cho phép. Nếu cần truyền một trạng thái Boolean kéo dài như `bIsAiming`, thường vẫn nên lưu trạng thái ở Character và để AnimBP đọc; đừng phát `Montage Play` lặp lại mỗi tick. Nếu Character muốn lấy AnimInstance, đường đi là `Mesh → Get Anim Instance → Cast` sang lớp AnimInstance tương ứng, sau khi kiểm tra hợp lệ.

## 5. Xây dựng AnimGraph với State Machine

Event Graph tạo **dữ liệu đầu vào**; AnimGraph tạo **pose đầu ra**. Mở AnimGraph của `ABP_PlayerCharacter`, tạo `State Machine` đặt tên `LocomotionSM`, nối nó vào `Output Pose`.

### 5.1. State trên mặt đất

Tạo state `Grounded`. Bên trong state, đặt node `BS_Locomotion` và nối biến `GroundSpeed` vào trục `Speed`, rồi nối pose ra `State Result`. Khi tốc độ tăng từ `0` đến `600`, Blend Space nội suy pose giữa Idle, Walk và Run.

### 5.2. State trên không

Tạo state `InAir`. Trong state này dùng `Sequence Player` của `JumpLoop` nối vào `State Result`. Với bộ clip đầy đủ, có thể mở rộng thành `JumpStart → FallLoop → Land` và dùng thời lượng animation, vận tốc `Z` hoặc điều kiện chạm đất; không bắt buộc cho bài cơ bản.

Tạo hai transition:

| Transition | Rule trong Transition Graph | Ý nghĩa |
| --- | --- | --- |
| `Grounded → InAir` | `bIsInAir == true` | CharacterMovement xác nhận nhân vật đang rời mặt đất |
| `InAir → Grounded` | `bIsInAir == false` | Nhân vật đã trở lại trạng thái di chuyển trên mặt đất |

Sơ đồ logic:

```mermaid
stateDiagram-v2
    [*] --> Grounded
    Grounded --> InAir: bIsInAir
    InAir --> Grounded: !bIsInAir
    note right of Grounded
      BS_Locomotion
      Input: GroundSpeed
    end note
    note right of InAir
      JumpLoop
    end note
```

**Transition Blend Duration** giúp hai pose chuyển mượt, nhưng quá dài có thể khiến hoạt ảnh nhảy phản ứng chậm. Đặt một giá trị ngắn, kiểm thử cảm giác điều khiển rồi điều chỉnh. Đừng dùng thời gian transition để che việc gửi sai `bIsInAir`.

### 5.3. Thêm trạng thái ngắm bắn

Nếu game có ngắm bắn, bạn có thể dùng `Blend Poses by Bool` với `bIsAiming` để đổi giữa pose thường và pose ngắm, hoặc dùng `Layered Blend per Bone` để chỉ áp phần thân trên của tư thế ngắm lên locomotion. Với vũ khí có hướng aim lên/xuống, `Aim Offset` sẽ phù hợp hơn một Boolean đơn lẻ. Các asset bổ sung phải tương thích Skeleton và có cấu hình blend đúng xương.

Không cần tạo hai bản sao đầy đủ của State Machine chỉ để thêm một tư thế ngắm nếu việc phân lớp pose đã đáp ứng yêu cầu.

## 6. Ví dụ tương đương với C++

Trong dự án dùng C++, có thể tạo lớp `UAnimInstance` riêng để tính biến ở tầng native; AnimBP chọn lớp này làm **Parent Class**, còn State Machine và Blend Space vẫn được dựng trong editor. Ví dụ dưới đây lấy dữ liệu phổ biến từ mọi `ACharacter`:

**`MyLocomotionAnimInstance.h`**

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "MyLocomotionAnimInstance.generated.h"

class ACharacter;

UCLASS(Blueprintable)
class UMyLocomotionAnimInstance : public UAnimInstance
{
    GENERATED_BODY()

public:
    virtual void NativeInitializeAnimation() override;
    virtual void NativeUpdateAnimation(float DeltaSeconds) override;

    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    float GroundSpeed = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
    bool bIsInAir = false;

private:
    TWeakObjectPtr<ACharacter> CachedCharacter;
};
```

**`MyLocomotionAnimInstance.cpp`**

```cpp
#include "MyLocomotionAnimInstance.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"

void UMyLocomotionAnimInstance::NativeInitializeAnimation()
{
    Super::NativeInitializeAnimation();
    CachedCharacter = Cast<ACharacter>(TryGetPawnOwner());
}

void UMyLocomotionAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
    Super::NativeUpdateAnimation(DeltaSeconds);

    ACharacter* Character = CachedCharacter.Get();
    if (!IsValid(Character))
    {
        Character = Cast<ACharacter>(TryGetPawnOwner());
        CachedCharacter = Character;
    }

    if (!IsValid(Character))
    {
        GroundSpeed = 0.0f;
        bIsInAir = false;
        return;
    }

    const FVector Velocity = Character->GetVelocity();
    GroundSpeed = FVector(Velocity.X, Velocity.Y, 0.0f).Size();

    const UCharacterMovementComponent* Movement = Character->GetCharacterMovement();
    bIsInAir = Movement != nullptr && Movement->IsFalling();
}
```

Ví dụ dùng `TWeakObjectPtr` để cache nhân vật mà không giữ sống Actor sau khi nó bị hủy. Khi owner thay đổi, AnimInstance cần được khởi tạo lại hoặc cập nhật cache phù hợp; nếu dự án có cơ chế thay Skeletal Mesh/owner lúc runtime, nên thiết kế thêm bước xác minh cache có trỏ đúng owner hiện tại. Biến `bIsAiming` không xuất hiện trong lớp chung này vì nó phụ thuộc **lớp nhân vật cụ thể** của game; để thêm nó, dùng lớp Character riêng (hoặc interface/getter có hợp đồng rõ ràng) và đọc trạng thái đó trong cùng luồng cập nhật.

`NativeUpdateAnimation` phù hợp làm ví dụ rõ ràng về dữ liệu gameplay → AnimBP. Nếu triển khai hệ thống hoạt ảnh lớn trong UE5, hãy cân nhắc **Blueprint Thread Safe Update Animation** và node **Property Access** để cung cấp dữ liệu cho bước cập nhật có thể chạy trên worker thread. Không tùy tiện gọi hàm trên Actor/Component từ một hàm khai báo thread-safe; chỉ dùng các property access và API được engine hỗ trợ an toàn trong ngữ cảnh đó. Việc `NativeUpdateAnimation` trong ví dụ không đồng nghĩa mọi thao tác đọc UObject đều an toàn nếu chuyển nguyên xi sang callback đa luồng.

## 7. Bài thực hành từng bước

1. Tạo `BS_Locomotion` 1D với `Idle`, `Walk`, `Run`; kiểm tra cùng Skeleton và mốc tốc độ khớp với `Max Walk Speed`.
2. Tạo `ABP_PlayerCharacter`, gán vào `Mesh` của `BP_PlayerCharacter` bằng `Use Animation Blueprint`.
3. Khai báo `CharacterRef`, `GroundSpeed`, `bIsInAir`, `bIsAiming` trong AnimBP; khai báo `bIsAiming` trên Character nếu muốn kiểm tra chức năng ngắm.
4. Trong `Initialize Animation`, lấy owner và Cast. Trong `Update Animation`, bổ sung nhánh phục hồi owner chưa hợp lệ rồi đọc `Velocity`, `Is Falling` và `bIsAiming`.
5. Trong AnimGraph, nối `LocomotionSM` vào Output Pose; tạo `Grounded` với Blend Space và `InAir` với animation nhảy; đặt transition bằng `bIsInAir`.
6. Chạy Play In Editor (PIE). Quan sát AnimBP **Debug Filter** để chọn đúng instance đang chạy, rồi di chuyển, dừng lại và nhảy.
7. Nếu có trạng thái ngắm, bật/tắt `bIsAiming` bằng input/gameplay ở Character và quan sát biến AnimBP trước khi gắn node blend pose.

### Tiêu chí kiểm thử

| Hành động | Giá trị kỳ vọng | Pose kỳ vọng |
| --- | --- | --- |
| Đứng yên trên nền | `GroundSpeed` xấp xỉ `0`, `bIsInAir = false` | Idle |
| Đi/chạy trên nền | `GroundSpeed` tăng theo vận tốc ngang, `bIsInAir = false` | Blend sang Walk/Run |
| Nhảy hoặc rơi | `bIsInAir = true` | State `InAir` |
| Chạm đất | `bIsInAir = false` | Trở về `Grounded` |
| Bật chế độ ngắm | `bIsAiming = true` (nếu đã cấu hình) | Nhánh/pose ngắm được kích hoạt |
| Owner chưa hợp lệ khi preview | Không truy cập vào tham chiếu `None`; biến về giá trị an toàn | Không xảy ra lỗi Blueprint Runtime |

## 8. Gỡ lỗi các tình huống thường gặp

| Hiện tượng | Nguyên nhân cần kiểm tra | Cách xử lý |
| --- | --- | --- |
| Nhân vật di chuyển nhưng vẫn Idle | `GroundSpeed = 0`, AnimBP không được gán hoặc debug sai instance | Kiểm tra `Mesh.Animation Mode`, `Anim Class`, `Debug Filter`, đường node `Get Velocity → Vector Length XY` |
| `Cast To BP_PlayerCharacter` thất bại | Mesh không thuộc Pawn phù hợp; owner chưa sẵn sàng; class không đúng | Xem `Try Get Pawn Owner`/`Get Owning Actor`; xác minh class thực tế và thử cache lại ở Update |
| Nhảy nhưng vẫn dùng pose chạy | `bIsInAir` không được cập nhật hoặc transition viết ngược | Kiểm tra `CharacterMovement.Is Falling`, rule `Grounded → InAir` và state machine thực sự nối vào Output Pose |
| Tốc độ tăng bất thường khi rơi | Đang dùng độ dài vận tốc 3D | Dùng `Vector Length XY` |
| Run bị trượt chân | Tốc độ animation và tốc độ di chuyển gameplay không khớp | Hiệu chỉnh trục Blend Space, clip, `Max Walk Speed` và phương án root motion |
| Biến đúng nhưng pose không thay đổi | Biến chưa nối vào Blend Space/transition hoặc animation không tương thích | Kiểm tra AnimGraph, asset, Skeleton và state đang active |
| Sau respawn hoạt ảnh đứng yên | Cache owner cũ/mất hiệu lực | Kiểm tra tham chiếu lúc Update và khởi tạo lại khi owner/Mesh thay đổi |

Trong editor, mở AnimBP, chọn nhân vật đang Play tại **Debug Filter** và quan sát biến được cập nhật theo frame. Dùng `Print String` tạm thời tại event update chỉ khi cần; log mỗi frame dễ gây nhiễu và làm chậm việc debug. Có thể dùng công cụ animation debugging của Unreal để xem state đang active và đường chuyển state.

## 9. Những lưu ý khi đưa vào game thực tế

**Quyền sở hữu dữ liệu:** `bIsAiming`, chế độ đi/chạy, trạng thái cho phép tấn công nên có nguồn sự thật trong Character hoặc hệ thống gameplay phù hợp. AnimBP chỉ chuyển các trạng thái đó thành pose. Biến AnimBP dùng để hiển thị **không tự đồng bộ mạng**; trong multiplayer, trạng thái gameplay tùy biến cần được replicate hoặc suy ra đúng cách ở mỗi client. Vận tốc của nhân vật sử dụng Character Movement có cơ chế mô phỏng/đồng bộ riêng, nhưng cũng phải kiểm thử góc nhìn client và server.

**Hiệu năng:** cache tham chiếu đúng vòng đời, tránh `Get All Actors of Class` hay những truy vấn thế giới tốn chi phí trong `Update Animation`. Với dự án lớn, việc chọn property access và animation update an toàn cho đa luồng sẽ quan trọng hơn. Tách logic locomotion, aim, montage và additive pose thành các lớp dễ kiểm soát thay vì dồn mọi điều kiện vào một transition.

**Khớp chuyển động và pose:** character movement thông thường điều khiển vị trí nhân vật, còn animation thể hiện chuyển động đó (in-place). Khi dùng **root motion**, animation có thể đóng góp vào chuyển động thực của Actor; cần thiết kế lại cách chọn clip, thời điểm áp dụng root motion và kiểm tra tính nhất quán với Character Movement. Không suy rằng việc tính `GroundSpeed` từ vận tốc luôn đủ cho mọi thiết kế root motion.

**Kiểm soát độ mượt:** có thể nội suy thông số Blend Space nếu cần, nhưng đừng làm trễ cờ gameplay quan trọng hoặc che lỗi logic transition bằng smoothing. Ví dụ, `bIsInAir` nên phản ánh trạng thái rơi thực tế; việc blend pose mượt do transition đảm nhiệm.

## 10. Câu hỏi tự kiểm tra

1. Vì sao `GroundSpeed` thường được tính từ vận tốc XY thay vì độ dài vector XYZ?
2. Nếu nhân vật nhấn nút nhảy nhưng đang bị chặn phía trên, nên dùng cờ input hay `IsFalling()` để chọn state trên không? Vì sao?
3. Tại sao một AnimBP có thể không lấy được `CharacterRef` ngay tại `Initialize Animation`, và nhánh phục hồi nên đặt ở đâu?
4. Khi trạng thái `bIsAiming` phải hiển thị cho tất cả người chơi trong multiplayer, dữ liệu cần được quản lý/đồng bộ tại đâu?
5. Tại sao chuyển code đọc `CharacterMovementComponent` từ `NativeUpdateAnimation` sang một callback animation chạy đa luồng cần xem xét lại khả năng thread-safe?

**Tự đối chiếu ngắn:** (1) Loại tốc độ đứng/nhảy theo trục Z khỏi tham số đi/chạy; (2) chọn trạng thái movement thực tế, không lấy input làm bằng chứng đã rời đất; (3) owner có thể chưa sẵn sàng hoặc thay đổi nên xác minh và thử lại ở Update; (4) trạng thái gameplay thuộc Character/hệ thống gameplay và phải đồng bộ phù hợp, AnimBP đọc để hiển thị; (5) UObject/Component không mặc nhiên an toàn khi truy cập từ worker thread, cần Property Access/API được hỗ trợ.

Sau bài này, một AnimBP cơ bản đã có chu trình dữ liệu rõ ràng: **Character/Movement xác định trạng thái → AnimInstance đọc và chuẩn hóa tham số → AnimGraph chọn pose**. Đây là nền tảng để bổ sung quay người, strafe, aim offset, montage tấn công, animation layer và các hệ thống hoạt ảnh phức tạp hơn.
