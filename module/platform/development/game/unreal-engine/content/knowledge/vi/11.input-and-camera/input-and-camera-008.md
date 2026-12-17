# Chuyển camera và điều chỉnh góc nhìn theo ngữ cảnh tương tác

> **Trọng tâm bài học:** Ngữ cảnh “đang xem hiện vật” là ý định của ứng dụng, không đồng nhất với Pawn đang được điều khiển hoặc Actor mà PlayerCameraManager dùng làm nguồn nhìn. **Nguyên tắc cốt lõi:** Chỉ một router được ghi pose output trong thời hạn nó còn sở hữu view target; yêu cầu mới chụp pose hiện hành, còn mất quyền hoặc kết thúc World phải chấm dứt đường ghi chứ không giành camera lại.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt Pawn, view target, camera nguồn và pose được dùng để trình bày.
2. Chọn giữa blend view target của engine và một output rig được ứng dụng nội suy.
3. Chuyển ngữ cảnh từ pose hiện hành thay vì nhảy về mốc đầu của chuyển động cũ.
4. Điều chỉnh FOV trong miền của từng ngữ cảnh, không thay đổi khoảng cách hoặc quyền điều khiển ngoài ý định.
5. Dọn vòng cập nhật khi đóng, mất nguồn camera hoặc kết thúc World mà không giành lại camera từ hệ thống khác.
6. Viết bằng chứng riêng cho trạng thái logic, pose component và hình ảnh thực tế; không dùng một Delay làm chứng nhận ảnh đã ổn định.

Bài thuộc chương **Input và camera**, trong module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Toàn bộ ví dụ là trình bày hiện vật trong một không gian ảo; không có mô phỏng điều khiển thiết bị ngoài đời, combat, nhận diện mục tiêu hoặc hệ thống mạng.

## 1. Ba câu hỏi trước khi đặt node đổi camera

### 1.1. Ai đang được điều khiển?

`PlayerController.GetPawn` trả về đại diện mà Controller đang điều khiển. Việc nhìn qua một CameraActor không tự biến CameraActor ấy thành Pawn. Trong ca này, Pawn vẫn là cùng một instance từ lúc vào map đến lúc dừng ca; không có `Possess` hoặc `UnPossess` trong bộ điều phối camera.

### 1.2. Ai cung cấp điểm nhìn?

View target là Actor mà đường camera đang lấy làm nguồn. Camera Component mô tả vị trí, hướng, phép chiếu, FOV và các tham số hình ảnh của một nguồn nhìn. Với hành vi mặc định thích hợp, một Actor làm view target có thể cung cấp Camera Component của nó. Đây là hợp đồng cần phân biệt với quyền điều khiển. [UCameraComponent — API Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent?application_version=5.5)

Trong sản phẩm của bài:

- `OutputRig` là view target thật của Controller trong suốt thời gian router hoạt động.
- `HomeAnchor`, `GlassAnchor` và `TextileAnchor` là các điểm soạn bố cục.
- Router đọc một pose từ anchor, rồi cập nhật Camera Component của OutputRig.
- Chuyển từ Glass sang Textile là thay ngữ cảnh và pose đích, **không** gọi SetViewTarget sang TextileAnchor.
- Khi đóng router, nó có thể cut sang HomeAnchor như một đường trả camera rõ ràng, nếu vẫn giữ quyền với OutputRig và Home còn dùng được.

### 1.3. Hình ảnh cuối được tổng hợp ở đâu?

PlayerCameraManager là bộ quản lý camera cho một người chơi và tham gia xác định view cuối. Pose trên component là đầu vào của đường ấy, không phải một ảnh đã render hoặc một chứng nhận mọi hiệu ứng camera đều đã kết thúc. [APlayerCameraManager — API Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/APlayerCameraManager?application_version=5.5)

Baseline không có Sequencer, shake, modifier, HMD hoặc writer camera khác. Thêm chúng cần hợp đồng và phép đo mới; oracle component không chứng nhận ảnh cuối.

## 2. Hai cách chuyển và lý do chọn một cách

### 2.1. Blend view target của engine

`SetViewTargetWithBlend` nhận Actor đích, thời lượng và hàm blend. `bLockOutgoing` khóa phần outgoing theo pose camera của frame trước cho phần còn lại của blend; nó không khóa Pawn, không pause World và không kiểm tra tường cho đường camera. Hàm trả void, không trả một giao dịch “đã render xong”. [APlayerController::SetViewTargetWithBlend — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5)

Cách này rất phù hợp khi cần chuyển giữa các camera Actor mà engine quản lý. Tuy nhiên, khi người xem liên tục đổi hiện vật, yêu cầu thiết kế còn phải trả lời:

- Yêu cầu mới lấy pose đang hiển thị hay lấy mốc đích của lượt cũ làm điểm bắt đầu?
- Saved FOV thuộc từng hiện vật, camera nguồn hay toàn bộ phiên xem?
- Khi nguồn biến mất hoặc hệ thống khác nhận view target, ai còn được cập nhật và ai phải dừng?

Không trả lời các câu ấy bằng cách đặt một Delay bằng BlendTime sau mỗi lần bấm.

### 2.2. Một output rig, một bộ nội suy

Bài chọn một output rig và tự nội suy ba đại lượng: location, rotation và FOV. Một Timeline duy nhất phát t từ 0 tới 1. Mọi yêu cầu hợp lệ dừng Timeline ấy, chụp pose output hiện tại, chụp pose đích mới và phát lại từ đầu.

Đánh đổi là ứng dụng phải tự quản lý đường chuyển và cleanup. Bù lại, ca có oracle rõ:

- Một cặp endpoints cố định cho mỗi yêu cầu, cùng t đã ghi, đủ để tính pose component kỳ vọng.
- Ba giá trị Saved FOV độc lập cho phép kiểm tra quay lại hiện vật mà không sửa camera nguồn.
- View target thật giữ là OutputRig khi hoạt động; sự thay đổi RequestedContext không được diễn giải thành possession mới.

Đây không phải một hệ thống camera tổng quát. Nó không tính né tường, theo nhân vật chuyển động, lens vật lý, camera collision hoặc mạng. Không dùng “có blend mượt” để suy ra đường bay qua không gian đã an toàn về mặt hình học.

## 3. Sản phẩm mẫu: bộ điều phối GalleryContextViews

### 3.1. Dữ kiện cố định

Tạo một project C++ thử nghiệm UE 5.6, module minh họa `GalleryContextViews`, chạy một người ở Standalone. Các API C++ ghim phiên bản ở phần tham khảo có thể hiển thị nhánh 5.5; khi tích hợp phải đối chiếu header của engine thực tế. Bài không báo rằng source đã build hoặc chạy trong một phiên Unreal.

Các CameraAnchor có pose camera world như sau, đơn vị vị trí là cm và rotation là degree:

| Vai trò | Location X/Y/Z | Rotation Pitch/Yaw/Roll | FOV gốc | Miền FOV được phép |
| --- | --- | --- | --- | --- |
| Home | (0, 0, 180) | (0, 0, 0) | 80 | 65..90 |
| Glass | (500, -200, 160) | (0, 90, 0) | 50 | 35..65 |
| Textile | (900, 200, 160) | (0, -90, 0) | 60 | 40..75 |
| OutputRig | Khởi tạo được router ghi theo Home | Theo Home | 80 sau Configure | Do pose hợp lệ quyết định |

Dựng sàn và đường nhìn/chuyển trống cho baseline. Đối chiếu Camera Component, không lấy mesh trang trí làm nguồn pose. Fixture không sweep.

Thời lượng chuyển ngữ cảnh là 0,8 giây Timeline; điều chỉnh hoặc reset FOV là 0,25 giây Timeline. Một nấc zoom thay FOV đích 5°. `Narrow` giảm FOV, `Widen` tăng FOV. Miền số là chính sách học tập, không phải giá trị mặc định chung của Unreal.

### 3.2. Ý nghĩa của state

Tạo enum Blueprint `E_GalleryViewState`:

| State | Ý nghĩa |
| --- | --- |
| Stopped | Router chưa cấu hình hoặc đã đóng có chủ đích |
| Ready | Router đã đặt xong pose đích của yêu cầu hiện hành |
| Transitioning | Timeline hiện hành đang cập nhật output |
| Faulted | Router đã bỏ quyền nhận lệnh vì mất điều kiện; cần Configure lại có chủ đích |

Tạo enum `E_GalleryViewContext` với đúng ba giá trị theo thứ tự: Home, Glass, Textile.

`RequestedContext` nói về ngữ cảnh đang được yêu cầu. Khi chuyển Home → Glass mới bắt đầu, giá trị ấy đã là Glass, nhưng camera chưa ở tọa độ Glass. UI có thể ghi “Đang mở Glass”, không được gọi pose hiện tại là pose Glass hoàn chỉnh chỉ vì enum đã đổi.

`Ready` chỉ chứng nhận phần cập nhật do router quản lý đã đặt pose đích. Nó không thay bằng chứng ảnh render, âm thanh, load nội dung hoặc chất lượng trên mọi tỷ lệ màn hình.

### 3.3. Quy tắc chen ngang

1. Yêu cầu ngữ cảnh khác hợp lệ được ưu tiên mới nhất.
2. Yêu cầu lại đúng ngữ cảnh đang chọn trả `CONTEXT_ALREADY_SELECTED`, không restart chuyển động.
3. Zoom được phép trong Ready hoặc Transitioning; nó tạo một lượt nội suy mới từ pose output hiện tại tới cùng destination location/rotation với FOV mới.
4. Zoom không đọc lại transform anchor. Nếu người soạn di chuyển anchor khi đang xem, yêu cầu zoom không khiến camera vô tình đi theo mốc mới.
5. Chọn ngữ cảnh khác đọc snapshot transform mới của anchor đó.
6. Đóng thì dừng Timeline ngay trước khi trả camera; không có Finished cũ được dùng để mở lại.
7. Mất view target vào tay hệ thống khác là mất ownership. Router ngừng ghi, không Tick gọi SetViewTarget để giành lại.

Saved FOV được giữ riêng cho Home/Glass/Textile trong một phiên Configure. Quay lại Glass giữ FOV mà người xem vừa chọn cho Glass. Configure mới sau Stop/Fault khởi tạo lại các giá trị từ anchor; nó không hứa persistence qua map hoặc qua lần chạy ứng dụng.

### 3.4. Luồng của một yêu cầu

```mermaid
flowchart TD
    A["Yêu cầu context hoặc FOV"] --> B{"Router đang cấu hình, đúng World và giữ view target?"}
    B -->|Không| C["Từ chối hoặc Fault; không giành camera"]
    B -->|Có| D{"Đầu vào và anchor hiện hành hợp lệ?"}
    D -->|Không| E["Từ chối trước khi dừng chuyển động"]
    D -->|Có| F["Chụp output và đích mới vào biến local"]
    F --> G["Dừng Timeline cũ"]
    G --> H["Cấp RequestId; commit endpoints và context"]
    H --> I["Transitioning; phát Timeline từ đầu"]
    I --> J{"Mỗi Update còn đủ điều kiện?"}
    J -->|Không| K["Stop; fallback Home nếu còn quyền và Home dùng được"]
    J -->|Có| L["Nội suy một pose rồi Apply"]
    L --> M{"Đặt pose đạt hợp đồng?"}
    M -->|Không| K
    M -->|Có, chưa cuối| I
    M -->|Có, hết Timeline| N["Apply đích cuối; Ready"]
    N --> A
```

Các cạnh mô tả một vòng đồng bộ trên game thread và một Timeline thuộc Controller. Không có background task hoặc callback chứa pointer tới anchor cũ.

## 4. Bootstrap native: camera nguồn có ranh giới sử dụng

Tạo bốn tệp:

```text
Source/GalleryContextViews/
  GalleryViewAnchor.h
  GalleryViewAnchor.cpp
  GalleryViewController.h
  GalleryViewController.cpp
```

Module hiện có cần `Core`, `CoreUObject` và `Engine`. Giữ module chính do project đã sinh; không thay toàn bộ Build.cs bằng một đoạn thiếu các dependency mà project của bạn đang dùng. Macro `GALLERYCONTEXTVIEWS_API` phải đổi nếu tên module thực khác.

### 4.1. GalleryViewAnchor.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraActor.h"
#include "GalleryViewAnchor.generated.h"

UCLASS()
class GALLERYCONTEXTVIEWS_API AGalleryViewAnchor
    : public ACameraActor
{
    GENERATED_BODY()

public:
    AGalleryViewAnchor();

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Gallery View")
    bool bAllowRouterWrite = false;

    UFUNCTION(BlueprintPure, Category = "Gallery View")
    bool IsUsableAnchor() const;

    UFUNCTION(BlueprintCallable, BlueprintPure = false, Category = "Gallery View")
    bool TryReadPose(
        FVector& OutLocation,
        FRotator& OutRotation,
        float& OutFOV) const;

    UFUNCTION(BlueprintCallable, Category = "Gallery View")
    bool TryApplyRouterPose(
        FVector NewLocation,
        FRotator NewRotation,
        float NewFOV);

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool bInGameplay = false;
};
```

### 4.2. GalleryViewAnchor.cpp

```cpp
#include "GalleryViewAnchor.h"

#include "Camera/CameraComponent.h"

AGalleryViewAnchor::AGalleryViewAnchor()
{
    PrimaryActorTick.bCanEverTick = false;

    if (UCameraComponent* Camera = GetCameraComponent())
    {
        Camera->SetMobility(EComponentMobility::Movable);
        Camera->bUsePawnControlRotation = false;
        Camera->PostProcessBlendWeight = 0.0f;
    }
}

void AGalleryViewAnchor::BeginPlay()
{
    Super::BeginPlay();
    bInGameplay = true;
}

void AGalleryViewAnchor::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bInGameplay = false;
    Super::EndPlay(EndPlayReason);
}

bool AGalleryViewAnchor::IsUsableAnchor() const
{
    const UCameraComponent* Camera = GetCameraComponent();

    return IsInGameThread()
        && bInGameplay
        && !IsActorBeingDestroyed()
        && IsValid(Camera)
        && Camera->IsRegistered()
        && Camera->IsActive()
        && Camera->ProjectionMode
            == ECameraProjectionMode::Perspective;
}

bool AGalleryViewAnchor::TryReadPose(
    FVector& OutLocation,
    FRotator& OutRotation,
    float& OutFOV) const
{
    OutLocation = FVector::ZeroVector;
    OutRotation = FRotator::ZeroRotator;
    OutFOV = 0.0f;

    if (!IsUsableAnchor())
    {
        return false;
    }

    const UCameraComponent* Camera = GetCameraComponent();
    const FVector Location = Camera->GetComponentLocation();
    const FRotator Rotation = Camera->GetComponentRotation();
    const float FOV = Camera->FieldOfView;

    if (Location.ContainsNaN()
        || Rotation.ContainsNaN()
        || !FMath::IsFinite(FOV)
        || FOV < 15.0f
        || FOV > 120.0f)
    {
        return false;
    }

    OutLocation = Location;
    OutRotation = Rotation;
    OutFOV = FOV;
    return true;
}

bool AGalleryViewAnchor::TryApplyRouterPose(
    FVector NewLocation,
    FRotator NewRotation,
    float NewFOV)
{
    if (!IsUsableAnchor()
        || !bAllowRouterWrite
        || NewLocation.ContainsNaN()
        || NewRotation.ContainsNaN()
        || !FMath::IsFinite(NewFOV)
        || NewFOV < 15.0f
        || NewFOV > 120.0f)
    {
        return false;
    }

    UCameraComponent* Camera = GetCameraComponent();

    if (Camera->GetMobility() != EComponentMobility::Movable)
    {
        return false;
    }

    Camera->SetWorldLocationAndRotation(
        NewLocation,
        NewRotation,
        false,
        nullptr,
        ETeleportType::TeleportPhysics);
    Camera->SetFieldOfView(NewFOV);

    return Camera->GetComponentLocation().Equals(
            NewLocation, 0.01)
        && Camera->GetComponentRotation().Equals(
            NewRotation, 0.01)
        && FMath::IsNearlyEqual(
            Camera->FieldOfView, NewFOV, 0.01f);
}
```

TryReadPose reset output khi lỗi; chỉ dùng pose khi bool của lần gọi hiện tại true. TryApply chỉ kiểm tra field component, không đo pixel/clipping.

Đặt pose không sweep và không tự né vật. Dùng camera world pose để tách khỏi Actor/relative pose; baseline giữ relative offset bằng 0.

### 4.3. GalleryViewController.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "GalleryViewController.generated.h"

UCLASS()
class GALLERYCONTEXTVIEWS_API AGalleryViewController
    : public APlayerController
{
    GENERATED_BODY()

public:
    AGalleryViewController();

    UFUNCTION(BlueprintPure, Category = "Gallery View")
    bool IsLocalStandaloneScope() const;

    UFUNCTION(BlueprintPure, Category = "Gallery View")
    bool IsActorInRouterWorld(AActor* Candidate) const;
};
```

### 4.4. GalleryViewController.cpp

```cpp
#include "GalleryViewController.h"

#include "Engine/World.h"

AGalleryViewController::AGalleryViewController()
{
    bAutoManageActiveCameraTarget = false;
}

bool AGalleryViewController::IsLocalStandaloneScope() const
{
    const UWorld* World = GetWorld();
    return IsInGameThread()
        && IsValid(World)
        && World->GetNetMode() == NM_Standalone
        && IsLocalController();
}

bool AGalleryViewController::IsActorInRouterWorld(
    AActor* Candidate) const
{
    return IsInGameThread()
        && IsValid(Candidate)
        && IsValid(GetWorld())
        && Candidate->GetWorld() == GetWorld();
}
```

Flag này làm rõ rằng bộ điều phối sẽ chọn view target, thay vì dựa vào việc engine tự chọn camera theo Pawn hoặc CameraActor tự kích hoạt. Nó không ngăn một Level Sequence hoặc code khác chủ động đổi view target. [AutoManageActiveCameraTarget — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/AutoManageActiveCameraTarget?application_version=5.5)


## 5. Dựng tài sản và một tuyến gọi duy nhất

### 5.1. Các Blueprint tối thiểu

Tạo:

1. `BP_GalleryViewAnchor` kế thừa `AGalleryViewAnchor`. Không thêm Tick, Timeline, input hoặc graph đổi camera vào lớp này.
2. `BP_GalleryViewRouter` kế thừa `AGalleryViewController`. Mọi state, Timeline và hàm ở mục 6–8 nằm tại đây.
3. `BP_GalleryViewPawn` kế thừa Pawn, có Scene root và một Camera Component; không có movement, input hoặc graph đổi view target.
4. `BP_GalleryViewMode` kế thừa GameModeBase, đặt PlayerControllerClass là BP_GalleryViewRouter và DefaultPawnClass là BP_GalleryViewPawn.
5. Map `L_GalleryContextViews`, ghi rõ override BP_GalleryViewMode trong World Settings.

Đặt bốn instance BP_GalleryViewAnchor, đổi nhãn thành `View_Output`, `View_Home`, `View_Glass`, `View_Textile`. Chỉ View_Output có `Allow Router Write=true`. Ba anchor nguồn để false. Camera Auto Activate for Player của cả bốn là Disabled; không tạo thêm một CameraActor có auto activate cho người chơi.

Dùng Camera Component world pose ở bảng mục 3, relative offset bằng 0. Perspective, FOV đúng bảng, PostProcessBlendWeight=0, ConstrainAspectRatio tắt; Output không có writer/parent chuyển động.

Đặt PlayerStart; chỉ dùng Pawn do GameMode tạo, không Auto Possess thứ hai. Pawn không movement giúp tách phép thử camera khỏi locomotion.

### 5.2. Đưa tham chiếu map vào Controller

Controller Blueprint là class asset, không giữ trực tiếp một tham chiếu “instance trong mọi map” bằng cách gán bừa từ editor. Dùng Level Blueprint của đúng map làm driver:

- Tạo các reference node tới bốn instance View_Output/Home/Glass/Textile.
- Tạo sự kiện phím `C Pressed` trong Level Blueprint, không lặp khi giữ.
- Lấy PlayerController 0 của **World này**, cast BP_GalleryViewRouter; dùng IsLocalStandaloneScope của lớp native để kiểm tra phạm vi.
- Nếu cast thành công, gọi `ConfigureViews` và truyền bốn reference theo đúng vai trò.
- In bool và LastResult; thất bại thì giữ ca chưa cấu hình, không tìm CameraActor đầu tiên để thay.

Player 0 chỉ hợp lệ cho driver một người Standalone này; splitscreen/mạng phải truyền đúng owning local player.

Không tự gọi Configure từ BeginPlay rồi thêm Delay khi thất bại. Phím C là một thao tác thử có chủ đích sau khi level đã khởi tạo. Nếu nguồn chưa available, nó trả lý do; người thực hành kiểm tra lớp/mốc khởi tạo rồi thử lại, không biến một độ trễ đoán thành dependency.

### 5.3. Bảng điều khiển gỡ lỗi

Trong BP_GalleryViewRouter, tạo các sự kiện phím đơn giản sau trên **Pressed**, Consume Input bật, Execute When Paused tắt. Chúng là driver học tập, không phải thiết kế Enhanced Input đầy đủ:

| Phím | Lời gọi |
| --- | --- |
| 1 | RequestContext(Home) |
| 2 | RequestContext(Glass) |
| 3 | RequestContext(Textile) |
| Z | AdjustFOV(-1) |
| X | AdjustFOV(+1) |
| R | ResetCurrentFOV |
| Backspace | StopViews |
| P | DumpSnapshot |

C chỉ ở Level Blueprint, phím khác chỉ ở Controller, không trùng tại Pawn/Widget. Mỗi event in bool/LastResult và DumpSnapshot; không Delay đánh hoàn tất.

Baseline không có menu focus. Widget tùy chọn chỉ đọc; nút bấm thật cần hợp nhất tuyến input/focus riêng.

## 6. State và các helper của BP_GalleryViewRouter

### 6.1. Biến cần tạo

Đặt các biến nội bộ private, không Blueprint Read Write từ Widget:

| Tên | Kiểu | Giá trị khởi đầu / ý nghĩa |
| --- | --- | --- |
| bConfigured | bool | false |
| bChanging | bool | false; chặn tái nhập trong đoạn commit |
| State | E_GalleryViewState | Stopped |
| RequestedContext | E_GalleryViewContext | Home |
| OutputRig/HomeAnchor/GlassAnchor/TextileAnchor | BP_GalleryViewAnchor object reference | None |
| ActiveAnchor | BP_GalleryViewAnchor object reference | None |
| BaseHomeFOV/BaseGlassFOV/BaseTextileFOV | float | 0 cho tới Configure |
| SavedHomeFOV/SavedGlassFOV/SavedTextileFOV | float | 0 cho tới Configure |
| FromLocation/ToLocation | Vector | Zero |
| FromRotation/ToRotation | Rotator | Zero |
| FromFOV/ToFOV | float | 0 |
| LastIssuedRequest | Integer | 0; không reset khi Stop |
| ActiveRequestId | Integer | 0; không dùng 0 làm yêu cầu đang chạy |
| LastT | float | 0 |
| LastResult | String | NOT_CONFIGURED |

Bật Tick của Controller Blueprint để kiểm tra mất ownership và active source cả khi pose đang Ready. Việc nội suy vẫn chỉ ở Timeline Update. Event Tick **không** Lerp, không ghi transform và không gọi SetViewTarget hằng frame.

Kiểm tra cùng World bằng IsActorInRouterWorld từ native, không giả node Blueprint GetWorld tùy ý. Hai helper không sửa camera.

### 6.2. CheckLocalScope

Tạo function impure `CheckLocalScope` trả bool:

1. Kiểm tra `bChanging=false`.
2. Gọi `IsLocalStandaloneScope` của Self; helper native đã kiểm tra game thread, World, NetMode và local Controller.
3. Nếu một điều kiện sai, trả false và LastResult là `BUSY_OR_WRONG_SCOPE`.

Đây là guard phạm vi, không phải phân quyền mạng. Đừng chỉ dùng HasAuthority rồi nhận rằng ca đã tự giới hạn Standalone: host của listen server cũng có authority.

Các hàm được Timeline gọi nội bộ không dùng CheckLocalScope để ghi đè diagnostic BUSY. Chúng dùng helper kiểm tra World/local và ownership ở mục kế tiếp; không bao giờ được gọi khi bChanging đang true.

### 6.3. CheckOwnedOutput

Tạo function `CheckOwnedOutput` trả bool, không sửa camera:

1. bConfigured phải true và World/local scope còn đúng.
2. IsValid(OutputRig), `IsActorInRouterWorld(OutputRig)` phải true.
3. OutputRig.IsUsableAnchor phải true và AllowRouterWrite vẫn true.
4. `Get View Target` trên Self phải bằng OutputRig.

Nếu 2 hoặc 3 sai, gọi EnterFault(`OUTPUT_UNAVAILABLE`). Nếu 4 sai, gọi EnterFault(`VIEW_OWNERSHIP_LOST`). Không gọi SetViewTarget trong helper này. Nếu bConfigured đã false thì chỉ trả false, không lặp EnterFault.

### 6.4. ResolveContext và các giá trị FOV

`ResolveContext(Context)` dùng Switch on E_GalleryViewContext:

- Home → HomeAnchor, BaseHomeFOV, SavedHomeFOV, Min=65, Max=90.
- Glass → GlassAnchor, BaseGlassFOV, SavedGlassFOV, Min=35, Max=65.
- Textile → TextileAnchor, BaseTextileFOV, SavedTextileFOV, Min=40, Max=75.

Hàm trả một bool hợp lệ cùng các output. Nếu có một đường enum không khớp, trả false/`UNKNOWN_CONTEXT`, không rơi về Home. Khi cần ghi Saved FOV, dùng function `StoreSavedFOV(Context, Value)` với cùng Switch; chỉ các đường commit mới được gọi.

### 6.5. EnterFault

Đây là helper nội bộ, không public cho Widget:

```text
EnterFault(Reason)
  TL_ContextPose.Stop
  bConfigured = false
  bChanging = false
  State = Faulted
  ActiveRequestId = 0
  LastResult = Reason
  clear OutputRig, HomeAnchor, GlassAnchor, TextileAnchor, ActiveAnchor
  return
```

EnterFault không restore vì có thể bên khác đã nhận view. Không Destroy OutputRig: quyền ghi pose không là quyền xóa Actor.

Cấu hình lại sau Fault cần refs hiện hành và sửa điều kiện trước. Saved FOV reset; LastIssuedRequest vẫn tăng trong Controller.

## 7. Configure và phát một lượt chuyển

### 7.1. ConfigureViews

Configure nhận bốn camera refs, trả bool/LastResult. Staging bằng local snapshot, không ghi member trước khi validation đạt.

**Preflight trước side effect:**

1. CheckLocalScope true; bConfigured phải false, State không Transitioning.
2. LastIssuedRequest nhỏ hơn 2.147.483.647; không tăng Integer qua biên.
3. Bốn reference đều IsValid, khác nhau từng cặp và cùng World với Controller.
4. Cả bốn IsUsableAnchor true.
5. Output.AllowRouterWrite true; ba nguồn đều false.
6. Gọi TryReadPose của cả bốn, giữ bool và output riêng. Tất cả phải true.
7. FOV của Home/Glass/Textile phải nằm trong miền tương ứng, không chỉ miền native 15..120.
8. Không có camera writer/auto activation cạnh tranh theo điều kiện setup của bài.

Điều kiện 8 là điều kiện tích hợp phải rà và thử, không có một node bool duy nhất chứng minh “toàn World không có writer khác”. Ghi nó trong checklist, đừng bịa một API FindAllCameraOwners.

Nếu bất kỳ điều kiện 1–7 sai, LastResult=`CONFIG_REJECTED` kèm mục sai; không Stop Timeline đang chạy của router khác, không xóa reference của hệ thống khác và không sửa FOV source để ép cấu hình qua.

**Commit sau preflight:**

1. bChanging=true; TL_ContextPose.Stop.
2. Gán bốn reference đã kiểm tra, ActiveAnchor=Home.
3. Gán Base FOV từ snapshot nguồn; copy sang Saved FOV.
4. From và To đều bằng snapshot Home; LastT=1.
5. Gọi Output.TryApplyRouterPose(HomeLocation, HomeRotation, HomeFOV).
6. Nếu false, EnterFault(`CONFIG_APPLY_FAILED`) rồi trả false. Không hứa rollback mọi field đã staging; router chưa được nhận Ready.
7. Gọi SetViewTargetWithBlend trên Self: NewViewTarget=Output, BlendTime=0, BlendFunc=Linear, BlendExp=1, LockOutgoing=false.
8. Kiểm tra lại IsValid(Output) và GetViewTarget==Output. Nếu sai, EnterFault(`CONFIG_VIEW_NOT_CONFIRMED`), trả false.
9. Tăng LastIssuedRequest, copy sang ActiveRequestId; RequestedContext=Home.
10. bConfigured=true; State=Ready; bChanging=false; LastResult=`CONFIGURED`; trả true.

BlendTime=0 ở bước 7 dùng để chuyển nguồn sang output rig, **không** phải lần blend 0,8 giây giữa các bố cục. Nội suy ngữ cảnh nằm hoàn toàn trong Timeline của bài. Hai bộ nội suy không được cùng chạy.

Hậu kiểm target không chứng nhận GPU render. Anchor Blueprint nền không có callback camera tùy biến; thêm tái nhập phải thiết kế lại commit.

### 7.2. Chuẩn bị yêu cầu ngữ cảnh

`RequestContext(NewContext)`:

1. CheckLocalScope và CheckOwnedOutput.
2. ResolveContext của NewContext thành Target/Base/Saved/Min/Max.
3. Nếu NewContext bằng RequestedContext, trả false/`CONTEXT_ALREADY_SELECTED`.
4. Target phải IsValid, cùng World, IsUsableAnchor; TryReadPose thành công.
5. Output.TryReadPose thành công; LastIssuedRequest còn miền.
6. Local destination location/rotation lấy từ Target snapshot; destination FOV lấy Saved của ngữ cảnh, không lấy FOV output giữa chừng.
7. Kiểm tra Saved nằm đúng miền.
8. Gọi `StartPreparedMove` với local output pose, destination pose, Target, NewContext, Duration=0,8.

Tất cả bước 2–7 trước TL.Stop. Vì vậy chọn một target đã mất không cắt dở chuyển động đang hợp lệ tới target khác. Diagnostic có thể đổi nhưng endpoints và Timeline cũ không bị restart.

### 7.3. Chuẩn bị yêu cầu FOV

`AdjustFOV(Direction)` chấp nhận **chỉ -1 hoặc +1**:

- Qua CheckLocalScope và CheckOwnedOutput.
- ActiveAnchor còn hợp lệ/cùng World/IsUsableAnchor.
- ResolveContext(RequestedContext) để đọc Saved/Min/Max.
- Candidate = Clamp(Saved + Direction × 5, Min, Max).
- Nếu Candidate gần bằng Saved trong 0,001°, trả false/`FOV_LIMIT` trước Stop.
- Chụp output pose hiện tại; kiểm tra còn miền RequestId.
- Destination location/rotation lấy **ToLocation/ToRotation đang lưu**, không đọc lại anchor.
- Destination FOV=Candidate.
- StoreSavedFOV của context rồi StartPreparedMove với Duration=0,25.

StoreSavedFOV chỉ được thực hiện sau toàn bộ preflight của StartPreparedMove đã đạt, hoặc đặt nó ngay trong commit cùng endpoints. Không ghi trước rồi để một lỗi RequestId làm Saved đổi nhưng lượt chuyển chưa được nhận.

`ResetCurrentFOV` có cùng quy trình, nhưng Candidate=Base FOV của context. Nếu đã ở Base, trả false/`FOV_ALREADY_BASE`. Nó reset FOV của ngữ cảnh hiện hành, không reset hai ngữ cảnh còn lại, không đưa camera về Home và không thay input mode.

`SetFieldOfView` là API đặt FOV của Camera Component. Trong Perspective, thông số FOV của component là góc nhìn ngang theo degree; không lấy số này làm khoảng cách tới vật thể hoặc zoom quang học của mọi loại camera. [SetFieldOfView — API Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent/SetFieldOfView?application_version=5.5)

### 7.4. StartPreparedMove

Đây là custom event nội bộ trong Event Graph, không là Blueprint function chứa node latent. Mọi function public phía trên hoàn tất preflight rồi gọi event này đồng bộ. Event không có Delay, timer, broadcast hoặc lời gọi tùy biến sang hệ thống khác.

Inputs gồm FromLoc/Rot/FOV, DestLoc/Rot/FOV, Anchor, Context, Duration và một cờ/cặp giá trị SavedFOV cần commit nếu là zoom. Chỉ ba caller đã nêu được dùng event; không expose cho UI gọi trực tiếp.

```text
StartPreparedMove(prevalidated inputs)
  bChanging = true
  TL_ContextPose.Stop
  LastIssuedRequest += 1
  ActiveRequestId = LastIssuedRequest
  copy From and To values into member endpoints
  ActiveAnchor = Anchor
  RequestedContext = Context
  commit SavedFOV if this is an FOV request
  LastT = 0
  State = Transitioning
  LastResult = MOVE_ACCEPTED
  TL_ContextPose.SetPlayRate(1 / Duration)
  bChanging = false
  TL_ContextPose.PlayFromStart
```

Bool được trả bởi caller nghĩa là yêu cầu đã qua preflight và được nhận, không chứng nhận Ready hoặc ảnh đã render. Update sau đó vẫn có thể Fault; UI phải đọc State và RequestId riêng.

Duration nội bộ chỉ 0,8/0,25, phải finite và >0 trước chia. Cut recovery không đi qua event này; duration từ UI cần validation mới.

Chụp From trước Stop. PlayFromStart reset track chứ không reset pose; không chèn SetTransform(Home) đầu lượt.

## 8. Timeline, pose và kết thúc

### 8.1. TL_ContextPose

Trong BP_GalleryViewRouter tạo đúng một Timeline:

- Name: `TL_ContextPose`.
- Length: 1,0 giây.
- Một float track `T`, hai key (0,0) và (1,1).
- Key interpolation Linear.
- Looping=false, AutoPlay=false, Replicated=false.
- Không event track, không Reverse, không SetNewTime trong driver.
- Không bật Ignore Time Dilation trong baseline.

Play from Start bắt đầu lại ở đầu Timeline; Set Play Rate thay tốc độ phát. Bài dùng track dài 1 giây để diễn đạt duration qua play rate, không sửa length mỗi lần yêu cầu. [Timeline Nodes — Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-nodes-in-unreal-engine?application_version=5.6)

Giữ game time bình thường, không World Pause hoặc time dilation trong baseline. Khi thực nghiệm các chế độ ấy, ghi cấu hình riêng; “0,8 giây Timeline” không là một cam kết 0,8 giây đồng hồ ngoài đời hoặc đúng một số frame cố định.

### 8.2. Update chỉ có một nơi ghi

Nối Update tới custom event `ApplyTimelineSample(T)`. Không gọi nó từ Event Tick. Trình tự:

1. Nếu bConfigured=false hoặc State khác Transitioning thì return.
2. Nếu bChanging=true thì return; các đường commit không phát callback ngoài hợp đồng.
3. CheckOwnedOutput; nếu fail thì return.
4. Nếu ActiveAnchor không hợp lệ/sai World/không usable, gọi RecoverToHome rồi return.
5. Clamp T trong 0..1 thành t; ghi LastT=t.
6. Tính a=t×t×(3−2×t).
7. Location=Lerp(Vector)(FromLocation, ToLocation, a).
8. Rotation=Lerp(Rotator)(FromRotation, ToRotation, a), **Shortest Path=true**.
9. FOV=Lerp(Float)(FromFOV, ToFOV, a).
10. Output.TryApplyRouterPose(Location, Rotation, FOV); false thì EnterFault(`APPLY_FAILED`).

Track đã linear, rồi graph mới tính smoothstep. Không chọn curve Auto ease trong Timeline nữa rồi vẫn gọi đó là cùng oracle; như vậy bạn đã ease hai lần.

Chọn Lerp Rotator/Shortest Path, so orientation bằng dung sai thay vì chuỗi Euler. Ca này không cần vòng quay nghệ thuật dài hơn 180°.

### 8.3. Finished có điều kiện

Finished nối tới event `FinishCurrentMove`:

1. Chỉ đi tiếp nếu bConfigured và State=Transitioning, bChanging=false.
2. CheckOwnedOutput và kiểm tra ActiveAnchor như Update.
3. Apply **ToLocation/ToRotation/ToFOV nguyên vẹn**, không tính lại từ float gần 1.
4. Apply false → EnterFault(`FINAL_APPLY_FAILED`).
5. LastT=1, State=Ready, LastResult=`MOVE_READY`; giữ ActiveRequestId để đối chiếu.

Chỉ Finished có guard được đánh Ready; không Delay Duration song song. Stop không được coi là hoàn tất yêu cầu.

Update/Finished dùng endpoints hiện hành. RequestId chỉ ghi identity; nó không tự hủy timer bên ngoài nếu bạn thêm timer.

### 8.4. Watchdog khi đã Ready

Event Tick của Controller:

- bConfigured=false → không làm gì.
- CheckOwnedOutput fail → không làm gì thêm vì helper đã Fault.
- Nếu ActiveAnchor mất/không usable → RecoverToHome.
- Nếu đang Ready nhưng valid → không ghi pose và không đọc lại transform anchor.
- Không GetAllActorsOfClass, không tự configure lại và không giành camera.

Update tự kiểm tra điều kiện ở đầu vì không được giả Event Tick luôn chạy trước Timeline. Hai đường chỉ dùng cùng policy; chỉ Timeline/nhánh cut được phép ghi pose.

### 8.5. RecoverToHome

Policy là “mất nguồn của ngữ cảnh đang xem thì đóng ngữ cảnh đó và thử về Home”, không phải “tìm camera nào còn sống”:

1. bChanging=true; TL.Stop để tạm ngừng mọi Update trong đoạn recovery.
2. Chỉ tiếp tục nếu vẫn bConfigured và CheckOwnedOutput true.
3. HomeAnchor phải khác None, cùng World, usable; TryReadPose true.
4. Dùng pose Home vừa đọc và SavedHomeFOV hợp lệ trong 65..90.
5. RequestId còn miền; tăng ID rồi ghi Output bằng pose Home trực tiếp.
6. Nếu apply đạt, đặt From=To=pose Home, ActiveAnchor=Home, RequestedContext=Home, LastT=1, State=Ready, bChanging=false, LastResult=`SOURCE_LOST_RETURNED_HOME`.
7. Nếu bất kỳ điều kiện cần thiết không đạt, EnterFault(`NO_HOME_RECOVERY`).

Recovery cut Home là nhánh riêng, không RequestContext có thể từ chối same-context. Cut ưu tiên dừng hành trình lỗi, có đánh đổi thị giác; không là rollback.

Unused anchor mất không lập tức dừng view hiện tại; RequestContext tới nó sẽ bị từ chối. Nếu Home mất khi đang xem Glass, xem Glass vẫn hoạt động, nhưng khả năng recovery/Stop về Home không còn. DumpSnapshot phải cho thấy HomeUsable=false để không giấu điều kiện này.

### 8.6. StopViews và EndPlay

StopViews khác với lỗi:

- Nếu bChanging thì từ chối BUSY.
- bChanging=true; TL.Stop trước, bConfigured=false để mọi Update sau đó không có quyền ghi.
- Nếu Output còn valid và GetViewTarget==Output, thử đọc Home còn usable.
- Nếu đọc được, gọi SetViewTargetWithBlend(Home,0,Linear,1,false). Đây là trả view target thật sang Home, không ghi pose output nữa.
- Nếu Home không dùng được, ghi `STOPPED_NO_HOME`; không tìm target tùy tiện, không hứa hình ảnh đã an toàn.
- Nếu GetViewTarget đã là Actor khác, không thay camera của bên đó; ghi `STOPPED_WITH_EXTERNAL_VIEW`.
- State=Stopped, ActiveRequestId=0, clear các reference, giữ LastIssuedRequest; bChanging=false.
- Gọi Stop lần nữa khi đã Stopped trả true/`ALREADY_STOPPED` và không sửa view target.

Khi trả view target thật sang Home, engine dùng Camera Component của Home với FOV gốc của nguồn, không dùng SavedHomeFOV của output. Stop không cam kết liên tục pose/FOV; đây là đường đóng, khác RequestContext(Home) hoặc recovery đang giữ router hoạt động.

Ở Controller Event EndPlay, chỉ Stop Timeline, bConfigured=false, State=Stopped, ActiveRequestId=0 và clear reference. **Không** gọi camera restore, Configure hoặc truy cập World đang teardown. Gọi Parent EndPlay theo luồng Blueprint bình thường.

Actor EndPlay có thể xuất hiện khi rời level hoặc kết thúc phiên, không chỉ khi người thử nhấn Destroy. Bộ nhớ còn tồn tại không đồng nghĩa Actor vẫn thuộc phiên gameplay hiện hành. [Actor Lifecycle — Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle)

## 9. Đối chiếu bằng số, không chỉ bằng cảm giác

### 9.1. Home tới Glass

Với t=0,5, smoothstep a=0,5. Output kỳ vọng là location (250,−100,170) cm, yaw45°, FOV 65°. State vẫn Transitioning, RequestedContext đã là Glass; Pawn cũ và actual view target OutputRig không đổi.

Tại t=0,25: a=0,15625; location=(78,125;−31,25;176,875), FOV 75,3125°. Chấm phẩy tách thành phần; đây là oracle, không log. Ghi t thật hoặc dùng graph toán riêng.

Không dùng Lerp(Current,Target,a) ở mỗi Update rồi nhận đó là cùng thuật toán. Mẫu giữ From cố định của một yêu cầu; chỉ yêu cầu mới chụp lại Current thành From.

### 9.2. Chen ngang và tính liên tục

Nếu Textile được yêu cầu tại sample t=0,5 của lượt trên, From mới là (250,−100,170), yaw45°, FOV 65°. To mới là (900,200,160), yaw−90°, FOV 60°. Tại t mới=0,5, output kỳ vọng là (575,50,165), yaw−22,5°, FOV 62,5°. Không có bước trở lại Home hoặc nhảy tới Glass hoàn chỉnh.

Liên tục pose không đồng nghĩa liên tục vận tốc. Smoothstep bắt đầu lại có tốc độ đầu bằng 0, nên đổi liên tục có thể gây cảm giác chậm lại. Muốn quỹ đạo nghệ thuật liên tục vận tốc cần model khác, không chỉ đổi tên curve.

### 9.3. FOV không phải dolly

Giảm FOV tại location cố định làm vùng nhìn hẹp hơn, không đưa camera tới gần vật thể. Trên mặt phẳng vuông góc trục nhìn, bề rộng hình học đơn giản tại khoảng cách d là `2d × tan(FOV/2)`. Với d=200 cm, FOV 60° cho khoảng 230,94 cm, FOV 40° cho khoảng 145,59 cm.

Phép tính chưa gồm aspect policy hoặc xử lý renderer. Clamp số đạt không chứng minh chữ dễ đọc, đường chuyển không cắt vật hoặc trải nghiệm dễ chịu. Đó là nhóm nghiệm thu thị giác riêng.

## 10. Ma trận nghiệm thu và hồ sơ chưa chạy

### 10.1. Baseline tuần tự

Mỗi hàng chuyển động dưới đây chỉ gửi sau khi hàng trước Ready. Dùng Controller mới có LastIssuedRequest=0; không thay Ready bằng Delay.

| Ca | Thao tác | Kỳ vọng |
| --- | --- | --- |
| B0 | C với bộ nền | Ready/Home, ID 1, FOV 80, view target OutputRig |
| B1 | 2, đợi Ready | Glass, ID 2, pose Glass/FOV 50 |
| B2 | 2 lần nữa | CONTEXT_ALREADY_SELECTED, ID vẫn 2, không restart |
| B3 | Z, đợi Ready | Glass, ID 3, Saved/output FOV 45 |
| B4 | 3, đợi Ready | Textile, ID 4, FOV 60 |
| B5 | 2, đợi Ready | Glass, ID 5, FOV 45 của riêng context |
| B6 | R, đợi Ready | Glass, ID 6, FOV 50 |
| B7 | 1, đợi Ready | Home, ID 7, FOV 80 |
| B8 | Backspace | Stopped, ActiveRequestId0, LastIssuedRequest7, view target Home nếu usable |

Pawn identity giữ nguyên B0–B8. Source anchor không bị router sửa. Sau B8, view target thật không còn phải bằng OutputRig. Các ca độc lập bên dưới dùng phiên/setup mới, không cộng số lần zoom của baseline.

### 10.2. Các biên cần thử riêng

| Ca | Điều kiện / hành động | Tiêu chí đối chiếu |
| --- | --- | --- |
| I01 | Home→Glass chưa Ready, gửi Textile | From mới bằng output đã chụp; cuối Textile, không quay Glass |
| I02 | Glass 50, Z ba lần rồi Z nữa |45,40,35; lần thứ tư FOV_LIMIT, không ID mới |
| I03 | Glass 35 rồi X |40, không nhảy base50 |
| I04 | Zoom khi đang chuyển Glass | To location/rotation giữ nguyên; From mới, duration0,25 |
| I05 | Sửa transform Glass sau Ready rồi zoom | Không đi theo mốc mới; Home rồi Glass mới chụp lại |
| I06 | FOV nguồn ngoài miền lúc Configure | CONFIG_REJECTED, không tự sửa nguồn |
| I07 | Output không cho router ghi | Configure từ chối |
| I08 | Trùng hai reference camera | Configure từ chối, không chọn thay |
| I09 | Mất active Glass, Home/output còn usable | Stop rồi recovery cut Home, ID mới/diagnostic rõ |
| I10 | Mất unused Glass khi đang Textile | Textile tiếp tục; chọn Glass bị chặn trước Stop |
| I11 | Bên khác đổi actual view target | Fault, ngừng ghi, không giành lại |
| I12 | Stop trong lúc chuyển | Không Update/Finished nào còn quyền ghi |
| I13 | Home mất, Glass còn valid, rồi Stop | STOPPED_NO_HOME, không tìm fallback tùy tiện |
| I14 | Output bị Destroy trong project thử | Fault, không đọc component qua ref lỗi |
| I15 | Controller ngoài phạm vi Standalone/local | Từ chối; chưa nghiệm thu mạng |
| I16 | Stop rồi Configure bằng bộ valid | Saved FOV khởi tạo lại; ID tiếp tục tăng |
| I17 | End PIE / rời World | Không restore hay Configure từ EndPlay |
| I18 | Thêm Sequencer giành camera | Cấu hình ngoài baseline; ghi ownership loss riêng |

“Mất” nguồn có thể tạo bằng Destroy **đúng Actor fixture** trong bản thử hoặc kết thúc phần level của nó. Hide không đồng nghĩa EndPlay. Không thử bằng camera tùy tiện của project sản phẩm. Ở I14, hình ảnh fallback của engine phải ghi thực tế, không có oracle ảnh được router hứa sẵn.

I01 cần ghi LastT và output trước lời gọi mới. Chỉ bấm nhanh mà không thu mốc giữa chưa chứng minh phép tính From. Không có race thread trong fixture: đây là thứ tự các sự kiện game thread.

### 10.3. DumpSnapshot và cổng chứng cứ

Getter chỉ đọc cần có: World/Controller/Pawn identity; State, bConfigured, RequestedContext; ActiveRequestId/LastIssuedRequest/LastT; LastResult; actual ViewTarget; OutputUsable/ActiveUsable/HomeUsable; From/To pose; Saved FOV; output pose **chỉ khi TryReadPose true**. Ref invalid thì in Unavailable, không gọi tên/component qua nó.

Getter PlayerCameraManager có thể bổ sung phép quan sát camera cuối, nhưng không được âm thầm dùng nó làm From rồi vẫn nhận đó là oracle output component. Đổi nguồn pose đầu là đổi hợp đồng.

Tất cả cổng sau hiện **NOT RUN**:

| Cổng | Chứng cứ cần thu |
| --- | --- |
| Native | UHT/compiler của bốn tệp, module/macro, engine patch/build |
| Asset/graph | Bốn refs, pose/flags, Timeline, class Controller/Pawn/Mode runtime |
| Baseline | Bool/diagnostic và snapshot B0–B8 cùng phiên |
| Toán/chen ngang | t thật, From/To và pose trước/sau I01/I04 |
| Ownership/lifecycle | Các ca độc lập, không đọc Actor đã EndPlay |
| Thị giác | Đường hình học, ảnh/video, aspect/màn hình và cảm giác FOV |

Build lỗi thì dừng runtime và giữ lỗi đầu tiên. Math harness đạt không thay Timeline integration; Ready không thay ảnh. Ca chưa dựng được giữ chưa thử, không điền PASS từ việc đọc guard.

## 11. Lý do thiết kế và ranh giới

| Lựa chọn | Vì sao chọn | Đánh đổi |
| --- | --- | --- |
| Một output rig | Một writer transform/FOV | Không tự phối hợp cinematic/camera stack |
| Snapshot destination | Không bị anchor dịch làm đổi mục tiêu giữa lượt | Không follow vật thể chuyển động |
| From lấy từ output hiện hành | Không nhảy về mốc cũ | Chưa liên tục vận tốc |
| Saved FOV từng context | Quay lại giữ lựa chọn đúng hiện vật | Không bền qua Configure/map/restart |
| Ownership mất thì nhường | Cleanup không tranh view | Caller phải quyết định lúc được mở lại |
| Native availability, Blueprint policy | Tách lifecycle khỏi ngữ cảnh | Bool không chứng minh hình học đường đi |

Movement/look và luật thắng màn nằm ngoài router. Không Pause/Disable Input hoặc gắn nghiệp vụ vào Timeline Finished chỉ vì đang inspect.

### 11.1. Bàn giao ca đầu-cuối và nhánh ngoại lệ

Bộ sản phẩm gồm bốn tệp bootstrap ở mục 4, các Blueprint/enum, map và bốn instance camera theo mục 3–8, graph driver và hồ sơ B0–B8 cùng những ca I độc lập. Source native chưa tạo sẵn Timeline, graph hay asset của người học; cần dựng, compile và chạy chúng trong engine thực tế trước khi nhận tích hợp. Baseline nhận đúng Home/Glass/Textile của bảng, không dùng source camera đã bị thay đổi từ một ca trước.

Một vòng sử dụng có thể nối Configure → Glass → Narrow → Textile → Glass → Reset → Home rồi Stop. Trước Stop, đầu ra cần đối chiếu là Pawn ban đầu không đổi, actual view target vẫn OutputRig, ngữ cảnh/FOV theo B0–B7 và đúng RequestId của từng yêu cầu được nhận. Sau Stop, phải đọc lại actual target: nó có thể là Home theo đường trả camera hợp lệ, không còn áp oracle “luôn OutputRig” của giai đoạn hoạt động. Bảng số và lời mô tả này là kỳ vọng, chưa có log hay binary engine được xác nhận.

Sáu lựa chọn trong bảng trên bảo vệ sáu ranh giới khác nhau. Một output rig ngăn hai đường ghi của chính fixture nhưng không khóa Sequencer; snapshot đích tránh follow ngoài ý định nhưng không né tường; chụp From hiện hành tránh nhảy pose nhưng không bảo đảm liên tục vận tốc. Saved FOV giữ lựa chọn theo context nhưng không phải SaveGame; nhường ownership không tự tìm nơi hiển thị an toàn; helper native xác định khả năng dùng Actor nhưng không chứng minh hình học đường chuyển. Muốn thêm một khả năng ngoài các ranh giới ấy cần thay cả hợp đồng và ca nghiệm thu liên quan.

**Từ chối trước và sau side effect:** RequestContext tới một unused anchor đã mất phải bị chặn trước Stop, để hành trình tới anchor hiện hành còn quyền tiếp tục. LastResult có thể đổi; không yêu cầu mọi byte state giữ nguyên. Ngược lại, Configure có thể đã apply pose Home lên Output trước khi hậu kiểm view target thất bại; EnterFault không tự phục hồi pose cũ và không hứa lấy camera lại. Giữ diagnostic cùng snapshot thực ở bước đầu lỗi, không gộp cả hai nhánh false thành “đã rollback”.

**Khi đang chuyển hoặc kết thúc:** Mất active source kích hoạt policy cut Home nếu còn đủ điều kiện; mất output hoặc ownership không được chữa bằng Tick giành view. Stop là đường đóng có thể đổi pose/FOV đột ngột theo camera Home thật, khác RequestContext(Home) có nội suy. EndPlay không dùng lại refs để restore. Các nhánh này mới được đặc tả trong recipe, chưa có bằng chứng đã kích hoạt trong Unreal.

### 11.2. Cổng chứng cứ không được thay thế nhau

Giữ sáu cổng ở mục 10.3 là **NOT RUN** cho tới khi có quan sát đúng loại của cùng phiên. Mỗi hồ sơ ghi engine patch/build, target/configuration, NetMode, map, class Controller và identity bốn anchor; không ghép ảnh từ binary cũ với graph đã sửa để nhận mã mới đạt.

- UHT hoặc Blueprint compile chưa đạt: lưu lỗi đầu tiên, dừng các cổng runtime; một class xuất hiện trong editor không chứng minh graph mới đã chạy.
- Ca toán đúng tại t=0,25: chỉ nhận phép tính trên các endpoints đã nêu. Muốn nhận chen ngang I01, cần LastT và pose output thật ngay trước yêu cầu mới; bấm nhanh mà không có sample không đủ.
- Ready đúng request: nhận phần cập nhật logic/component đã hoàn tất theo recipe, không tự nhận ảnh, clipping hoặc thời lượng ngoài đời. Các cổng thị giác, aspect và packaged cần dữ liệu riêng.
- I09/I10/I11: ghi rõ nguồn nào mất và actual view target trước/sau. Không dùng Hide thay EndPlay, không dùng một ca unused-source thay cho mất active source hay mất ownership.
- Nếu không tạo được một nhánh lỗi trong project thử, giữ nhánh ấy chưa thực hiện. Không sửa oracle, tự đổi State=Ready hoặc chèn Delay để làm phiếu trông đầy đủ.

Một lần Stop thành công cũng không chứng minh toàn bộ World đã ngừng Tick hoặc Pawn không nhận input từ hệ khác. Chỉ kết luận về đường cập nhật, refs và camera mà fixture có trách nhiệm quản lý.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Sửa |
| --- | --- | --- |
| Pawn không đổi bị coi là lỗi | Gộp possession và view | Ghi hai identity, không Possess camera |
| Blend kỳ lạ | Engine blend và output Lerp cùng ghi | Chỉ chọn Output lúc Configure |
| Chen ngang giật Home | From lấy ở Home/To cũ | Chụp output trước Stop |
| Zoom làm camera đi theo anchor | Đọc lại transform trong FOV request | Giữ To location/rotation |
| Cùng context không tới đích | Key repeat restart Timeline | Pressed và từ chối yêu cầu trùng |
| Curve sai oracle | Ease hai lần | Track Linear, smoothstep một lần |
| Quay vòng không chủ ý | Nội suy yaw thô | Lerp Rotator Shortest Path |
| Zoom không tiến gần bị coi là sai | Nhầm FOV với dolly | Đối chiếu location/FOV riêng |
| Delay cũ đặt Ready sau Stop | Hoàn tất ngoài ownership | Chỉ Finished có guard, thu hồi bConfigured |
| Map tự đổi view | Auto activation/writer khác | Fault khi mất view, không tranh mỗi Tick |
| Actor rời level còn được đọc | Nhầm bộ nhớ với lifecycle | Availability native, không lưu map ref bền |
| Stop xóa camera level | Nhầm quyền ghi với quyền xóa | Stop/return view, không Destroy |
| UI vẫn ghi Glass Ready khi Fault | Chỉ đọc context | State/readiness riêng, bỏ dữ liệu không còn quyền |
| Nhiều người dùng nhầm camera | player0 không đúng owner | Giữ mẫu Standalone, thiết kế local owner riêng |
| Xuyên vật dù pose cuối đúng | Không có collision đường chuyển | Sửa bố cục hoặc thêm policy/ca mới |
| Counter wrap | Thiếu guard | Từ chối trước increment |

## 13. Bài thực hành độc lập

### Bài 1. Đọc ba trường khác nhau

Snapshot: Pawn=P0, ViewTarget=Output0, RequestedContext=Textile, State=Transitioning; output giữa Glass và Textile. Có bằng chứng Pawn đổi hoặc đã tới Textile không? UI nên nói gì và cần thêm gì để nhận router hoàn tất?

### Bài 2. Sample và điểm đầu mới

Dùng Home/Glass ở bảng, tính a, location, FOV tại t=0,25. Nếu Textile được yêu cầu ngay sample ấy, From mới là gì và tại sao không lấy Glass hoàn chỉnh? Phân biệt phép tính với việc đã đo một frame.

### Bài 3. FOV theo context

Glass 50, Narrow ba lần, Narrow thêm một lần, Widen một lần; mỗi lần hợp lệ đợi Ready. Sau đó Textile rồi Glass. Liệt kê SavedGlass, lệnh nào cấp ID, FOV khi trở lại và tác dụng của ResetCurrentFOV.

### Bài 4. Stop quá sớm

Router đang Home→Glass. Bản sửa Stop Timeline trước rồi mới phát hiện Textile không available. Sai hợp đồng nào? Thứ tự đúng là gì? Diagnostic có được đổi không? Mọi false của router có cùng nghĩa không?

### Bài 5. Ownership và EndPlay

Sequence đổi view target sang CameraSequence. Router có nên giành lại Output, Stop có nên restore Home, EndPlay có nên Configure bằng refs cũ không? Giải thích từng ranh giới.

### Bài 6. Một phiếu PASS quá rộng

Có log Ready, component FOV 35 và ảnh đầy khung. Người thử kết luận: mọi màn hình đúng, không xuyên vật, đúng 0,8 giây thật, Pawn đổi và packaged đạt. Chỉ ra các kết luận thiếu chứng cứ; đề xuất ít nhất ba nhóm phép thu phù hợp.

## 14. Câu hỏi tự kiểm tra

1. Vì sao ba anchor không phải ba Pawn?
2. Khi nào fixture dùng SetViewTargetWithBlend?
3. LockOutgoing có pause World hay tránh tường không?
4. Vì sao From mới không lấy To cũ?
5. Vì sao Finished camera không quyết định thắng màn?
6. RequestId có tự hủy timer ngoài fixture không?
7. Ready có chứng nhận ảnh cuối đã nghiệm thu không?
8. Mất unused Glass khi đang Textile thì làm gì?
9. Active mất mà Home cũng hết usable thì hứa fallback nào?
10. Tắt auto management có loại hết camera writer không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Không có bằng chứng đổi Pawn; P0 vẫn là đại diện. Context là đích yêu cầu, không là pose đã tới. UI có thể ghi “Đang chuyển tới Textile”. Router cần Ready của đúng request, output đạt đích và ownership đúng; ảnh cần chứng cứ riêng.

**Bài 2.** a=0,15625; location=(78,125;−31,25;176,875), FOV 75,3125°. From mới là pose output ấy cùng rotation sample. Glass hoàn chỉnh chưa đạt, dùng nó sẽ nhảy qua đoạn còn lại. Toán tại một t không chứng minh Timeline đã lấy đúng sample; ghi LastT thật hoặc gọi graph toán độc lập.

**Bài 3.** 45,40,35; Narrow tiếp FOV_LIMIT không ID mới; Widen 40 có ID. Mỗi lệnh được nhận mới cấp ID. Textile giữ FOV riêng, quay Glass là 40. Reset đưa Glass về 50, không Home và không reset Textile.

**Bài 4.** Input không hợp lệ đã cắt hành trình hợp lệ. Resolve/validate source, đọc poses và kiểm tra counter trước Stop/commit. LastResult có thể đổi nhưng Timeline/endpoints phải giữ theo nhánh từ chối ấy. Không áp cho mọi false: mất output làm Fault, lỗi sau commit có thể đã đổi dữ liệu.

**Bài 5.** Cả ba đều không. Mất view thì fault/nhường; Stop không restore khi không còn sở hữu Output; EndPlay bỏ quyền và refs, không mở lại World đang kết thúc. Phiên mới cần refs/owner hiện hành.

**Bài 6.** Ready chỉ là router state; FOV field không đo collision, thời lượng thật hoặc packaged; ảnh không chứng minh Pawn đổi, fixture cố ý giữ Pawn. Thu riêng snapshots/ID/ownership; build/integration của đúng binary; Timeline/clock với t thực; ảnh/video nhiều aspect và đường chuyển; packaged riêng. Nhóm chưa có giữ NOT RUN.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Chúng là CameraActor bố cục, không được possess; Pawn là instance khác.
2. Configure cut sang Output; Stop có thể cut Home. Context dùng Timeline/endpoints.
3. Không; chỉ liên quan phần outgoing của blend engine.
4. Lượt cũ có thể chưa tới To; cần pose hiện hành để không giật.
5. Hiệu ứng trình bày có thể bị ngắt, không được sở hữu luật nghiệp vụ.
6. Không; mọi đường thêm mới cần policy và guard thực sự. Fixture không có timer ấy.
7. Không; component pose còn khác camera manager/renderer/aspect và ảnh quan sát.
8. Tiếp tục Textile nếu current/output valid, từ chối Request Glass trước Stop.
9. Không hứa camera tùy tiện; dừng và Fault, báo thiếu Home.
10. Không; code, Sequencer hoặc hệ camera khác vẫn có thể viết view/pose.

</details>

## 16. Checklist nghiệm thu

- [ ] Ghi riêng Pawn, actual view target và context.
- [ ] Tích hợp đủ bốn tệp, macro/generated include đúng.
- [ ] Bốn refs khác nhau, cùng World, đúng availability; chỉ Output cho ghi.
- [ ] Không camera auto activation/writer thứ hai trong baseline.
- [ ] Timeline 1 giây/linear, không loop/autoplay; ease một lần.
- [ ] From mới lấy output trước Stop, không reset Home.
- [ ] Saved/clamp FOV riêng; zoom không đọc lại anchor transform.
- [ ] Phân biệt từ chối trước commit với lỗi vận hành.
- [ ] Update/Finished tự kiểm tra quyền, không dựa Tick chạy trước.
- [ ] Stop thu hồi quyền; EndPlay không restore/Configure.
- [ ] Đối chiếu B0–B8 và từng ca độc lập, không ghép phiên.
- [ ] Giữ NOT RUN cho mọi mức bằng chứng chưa thu được.

## 17. Tài liệu tham khảo chính thức

1. [UCameraComponent — Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent?application_version=5.5): nguồn pose, perspective và FOV.
2. [SetViewTargetWithBlend — Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5): target, thời lượng và LockOutgoing.
3. [AutoManageActiveCameraTarget — Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/AutoManageActiveCameraTarget?application_version=5.5): cơ chế tự chọn target.
4. [APlayerCameraManager — Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/APlayerCameraManager?application_version=5.5): đường camera cuối và getter quan sát.
5. [SetFieldOfView — Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Camera/UCameraComponent/SetFieldOfView?application_version=5.5): setter FOV component.
6. [Timeline Nodes — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-nodes-in-unreal-engine?application_version=5.6): Play from Start, Stop, Play Rate.
7. [Timelines — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/timelines-in-unreal-engine?application_version=5.6): TimelineComponent và biến đổi theo thời gian.
8. [Actor Lifecycle — Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle): BeginPlay/EndPlay, khác với GC.
9. [UKismetMathLibrary — Epic UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/UKismetMathLibrary?application_version=5.8): RLerp/Lerp Rotator, Shortest Path; đối chiếu node/header 5.6 trước tích hợp.

Các API 5.5, hướng dẫn Timeline 5.6 và math 5.8 được ghi riêng để không giả một trang mới là build đã kiểm chứng. Actor Lifecycle hiện không ghim phiên bản và hiển thị 5.9 khi tra cứu. GalleryContextViews, miền FOV, router/graph và oracle là thiết kế học tập của bài; chưa có UHT/build, runtime hoặc packaged được xác nhận ở đây.
