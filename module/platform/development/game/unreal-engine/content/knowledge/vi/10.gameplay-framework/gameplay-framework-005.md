# PlayerController, possession và chuyển quyền điều khiển giữa các Pawn

> **Trọng tâm bài học:** Đổi góc nhìn không có nghĩa đã đổi đối tượng nhận lệnh. **Nguyên tắc cốt lõi:** Xem possession là một quan hệ điều khiển cần được kiểm tra ở cả Controller lẫn Pawn, rồi thiết kế input, camera và dữ liệu theo đúng thời hạn của từng bên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt PlayerController, Pawn đang được possess và Actor đang làm view target.
2. Đặt lệnh chọn quầy ở Controller để vẫn chọn lại được sau khi bỏ possession.
3. Chặn yêu cầu không hợp lệ trước khi gọi `Possess`, đồng thời đọc lại quan hệ sau lời gọi.
4. Giữ dữ liệu riêng của từng quầy khi đổi quầy, không tạo lại Pawn chỉ để chuyển quyền.
5. Tách hợp đồng đơn máy khỏi một thiết kế multiplayer cần server xác thực.
6. Lập phiếu kiểm chứng cho nhánh thành công, nhánh từ chối và camera xem trước.

## 1. Bối cảnh và phạm vi

Trong chương **Gameplay Framework** của module Unreal Engine với Blueprint và C++, bài này xây dựng một phòng triển lãm ảo có hai quầy tương tác. Người xem dùng cùng một PlayerController để lần lượt điều khiển quầy A hoặc quầy B; mỗi quầy giữ riêng góc của mô hình trưng bày. Một camera sảnh cung cấp góc nhìn khi người xem chưa điều khiển quầy nào.

Mốc tích hợp là UE 5.6 C++; API nhánh 5.5 được ghi rõ tại nguồn. **Mã chưa được build, chạy PIE hay kiểm thử packaged trong bài.** Ma trận ghi kỳ vọng cần tự đối chiếu.

Fixture cố ý chỉ chấp nhận `NM_Standalone`, một local player, một World và hai Pawn đặt sẵn trong cùng level. Không triển khai RPC, split-screen, streaming quầy, đổi map, lưu đĩa, AI hoặc chuyển quyền giữa hai người thật. Những giới hạn này là điều kiện của ví dụ, không phải giới hạn chung của Unreal.

## 2. Ba danh tính không được gộp

### 2.1. PlayerController là nơi nhận ý định

“Chọn A”, “chọn B”, “rời quầy” là các thao tác phải dùng được ngay cả khi không có Pawn. Vì vậy chúng nằm ở Controller, không chỉ ở quầy sắp bị bỏ điều khiển.

Epic mô tả Controller là Actor không có hình thể đại diện, có thể nhận/bỏ quyền điều khiển Pawn; mặc định mỗi Controller điều khiển một Pawn tại một thời điểm. [Controllers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/controllers-in-unreal-engine?application_version=5.6)

### 2.2. Pawn là một instance nhận lệnh

A/B có mã quầy, camera, mesh và nấc quay riêng. A ở nấc 2 rồi chuyển sang B không làm A biến mất hoặc chép nấc của A sang B. Possession thay quan hệ điều khiển, không sao chép toàn bộ state.

### 2.3. View target là nguồn góc nhìn

Người xem có thể nhìn B nhưng vẫn điều khiển A. Ghi riêng ba câu hỏi:

| Câu hỏi | Quan sát |
| --- | --- |
| Controller đang điều khiển ai? | `GetPawn()` |
| Pawn ghi nhận Controller nào? | `Pawn->GetController()` |
| Người xem đang nhìn ai? | `GetViewTarget()` |

Camera đổi không chứng minh quyền đổi. Hai chiều possession khớp cũng chưa chứng minh Pawn còn sẵn sàng gameplay. Pawn không còn Controller không đồng nghĩa đã Destroy hoặc mất dữ liệu.

Fixture có chế độ preview để chủ động tạo sự khác nhau này, thay vì đợi một lỗi camera tình cờ.

## 3. Hợp đồng chuyển quyền

### 3.1. Dữ kiện cố định

Hai instance `AGalleryControlStation` có `StationId` A/B, vị trí gợi ý `(0,0,0)` và `(0,800,0)` cm. Cả hai bắt đầu nấc 0, một vòng có 24 nấc, mỗi nấc 15 độ; trái từ 0 về 23, phải từ 23 về 0.

Pawn đứng yên; chỉ relative yaw của mesh thay đổi. Hai loại Auto Possess đều Disabled. Một `CameraActor` tên gợi ý `C_Lobby` nhìn toàn phòng khi không điều khiển quầy.

### 3.2. Validate trước side effect

Chỉ chọn khi đang trên game thread, Controller chưa EndPlay, có authority, local và standalone; cấu hình đã đăng ký; slot thuộc 0/1; target cùng World, ready, không thuộc Controller khác; current Pawn nếu có phải thuộc cặp đã đăng ký. Không có transition tái nhập hoặc fault chưa được release.

Các kiểm tra này giữ target sai không làm mất quầy đang dùng. API nhận slot trong registry nhỏ, không nhận một Pawn tùy ý rồi mặc định caller có quyền.

### 3.3. Kiểm tra lại sau lời gọi void

`Possess` trả void; sau gọi phải đối chiếu `GetPawn()==Target` và `Target->GetController()==this`, cùng readiness. Epic nêu API chạy trên network authority, còn lớp native dẫn xuất có thể lọc ở OnPossess. [AController::Possess — UE 5.5 API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5)

Lệch hậu điều kiện: log trạng thái thật, đặt fault, chặn chỉnh/chọn tiếp qua router, đưa view về Lobby nếu còn hợp lệ. Release có kiểm tra là đường trở lại. Đây không phải rollback bảo đảm khôi phục Pawn cũ sau mọi override.

Không gọi UnPossess rồi mới validate target. Engine có luồng xử lý Pawn hiện tại khi Possess target mới; dùng UnPossess riêng cho ý định rời hẳn. Hướng dẫn Epic cũ minh họa luồng này, không chứng nhận artifact UE 5 đã chạy. [Possessing Pawns — UE 4.27](https://dev.epicgames.com/documentation/unreal-engine/possessing-pawns?application_version=4.27)

### 3.4. Luồng chọn quầy và đường khôi phục có kiểm tra

Sơ đồ mô tả các cổng của `SelectStation`; nhánh release là một yêu cầu riêng của người vận hành sau lỗi, không phải một bước tự động khôi phục Pawn cũ. Mọi nhánh kết thúc đều cần đọc trạng thái thực, không suy quan hệ điều khiển từ một ảnh camera.

```mermaid
flowchart TD
    A["Yêu cầu chọn slot"] --> B{"Đúng phạm vi và không tái nhập"}
    B -->|Có| C{"Đã cấu hình và không fault"}
    B -->|Không| R["Từ chối trước chuyển quyền"]
    C -->|Có| D{"Target hợp lệ và sẵn sàng"}
    C -->|Không| R
    D -->|Có| E{"Target không bị chiếm; current rỗng hoặc thuộc registry"}
    D -->|Không| R
    E -->|Có| F{"Đang điều khiển đúng target"}
    E -->|Không| R
    F -->|Có| K["Đưa view về target không reset nấc"]
    F -->|Không| G["Guard rồi gọi Possess"]
    G --> H{"Hai chiều possession và readiness khớp"}
    H -->|Có| K
    H -->|Không| I["Đặt fault và thử view Lobby"]
    K --> J["Ghi snapshot thực tế và kết quả"]
    R --> J
    I --> J
    I -.->|Yêu cầu release riêng| L{"CanIssue và cấu hình đạt; current rỗng hoặc thuộc registry"}
    L -->|Không| R
    L -->|Có| M["Guard rồi UnPossess nếu cần"]
    M --> N{"Không còn quan hệ điều khiển cũ"}
    N -->|Có| O["Xóa fault và thử view Lobby"]
    N -->|Không| I
    O --> J
```

`PreviewStation` đi theo đường chỉ đổi view của mục 4, không đi qua `Possess` trong sơ đồ. Tương tự, một lệnh bị từ chối vẫn có thể cập nhật `LastOperation` và log; điều được giữ là quan hệ điều khiển/nấc theo hợp đồng, không phải mọi byte trạng thái đều bất biến.

## 4. Input và camera có tuyến riêng

### 4.1. Controller giữ phím chuyển quầy

Epic nêu việc đặt input ở PlayerController có ích khi thay đại diện điều khiển lúc chạy. Fixture dùng Controller làm router rồi gửi lệnh tới Pawn. [Player Controllers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/player-controllers-in-unreal-engine?application_version=5.6)

| Phím | Hàm | Ý nghĩa |
| --- | --- | --- |
| `1` / `2` | `SelectStation(0/1)` | Điều khiển và nhìn A/B |
| `0` | `ReleaseStation()` | Không Pawn, nhìn Lobby |
| Trái/phải | `TurnCurrent(-1/1)` | Chỉnh Pawn hiện hành |
| `V` | `PreviewStation(1)` | Chỉ nhìn B |
| `C` | `ReturnViewToCurrent()` | Nhìn lại Pawn hiện hành |
| `P` | `PrintState()` | Snapshot |

Binding trực tiếp giúp ca không cần Input Action asset. Đây không phải khuyến nghị bỏ Enhanced Input. Project có mapping/UI khác phải rà xung đột input stack.

### 4.2. Pawn xác nhận requester

`TryTurn` vẫn đòi requester hợp lệ và bằng `GetController()`. Gọi nhầm B khi đang điều khiển A phải bị từ chối. Đây là bất biến nội bộ đơn máy, không thay server validation.

### 4.3. Một nơi quản lý góc nhìn

Controller tắt `bAutoManageActiveCameraTarget` rồi đặt view target rõ ràng; camera quầy không dùng control rotation. Nhờ vậy preview không bị policy camera khác che khuất.

Mẫu dùng blend 0 để oracle không phụ thuộc thời gian chuyển cảnh. Sản phẩm có blend mượt phải tách mốc quyền điều khiển với mốc hoàn tất chuyển ảnh. [SetViewTargetWithBlend — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5)

## 5. Sản phẩm mẫu: chuyển quyền giữa hai quầy triển lãm

Tạo project C++ hoặc dùng một module game thử nghiệm riêng. Các tệp bên dưới dùng module tên `GallerySwapLab`, nên macro export là `GALLERYSWAPLAB_API`. Đổi macro theo module thật, không chép nguyên macro vào một project tên khác rồi quy lỗi UHT cho possession.

Đảm bảo Build.cs của module có các dependency cần thiết:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[]
    {
        "Core",
        "CoreUObject",
        "Engine",
        "InputCore"
    });
```

Không thay toàn bộ Build.cs nếu project đã có cấu hình khác. Đây là phần dependency để đối chiếu, không phải lệnh chạy build hay thay file trong repo đang học.

Bộ mã gồm sáu tệp:

```text
GalleryControlStation.h
GalleryControlStation.cpp
GallerySwapController.h
GallerySwapController.cpp
GallerySwapGameMode.h
GallerySwapGameMode.cpp
```

Giữ generated header là include cuối của mỗi header UCLASS. Có thể gán engine cube cho Visual hoặc đối chiếu nấc bằng log trước.

### 5.1. GalleryControlStation.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "GalleryControlStation.generated.h"

class USceneComponent;
class UStaticMeshComponent;
class UCameraComponent;

UCLASS(Blueprintable)
class GALLERYSWAPLAB_API AGalleryControlStation : public APawn
{
    GENERATED_BODY()

public:
    AGalleryControlStation();

    UFUNCTION(BlueprintPure, Category = "Gallery")
    FName GetStationId() const { return StationId; }

    UFUNCTION(BlueprintPure, Category = "Gallery")
    int32 GetDialStep() const { return DialStep; }

    UFUNCTION(BlueprintPure, Category = "Gallery")
    bool IsControlReady() const;

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool TryTurn(AController* Requester, int32 Direction);

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<USceneComponent> StationRoot;

    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<UStaticMeshComponent> Visual;

    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<UCameraComponent> StationCamera;

    UPROPERTY(EditInstanceOnly, Category = "Gallery")
    FName StationId = NAME_None;

    UPROPERTY(VisibleInstanceOnly, Transient, Category = "Gallery")
    int32 DialStep = 0;

    bool bControlOpen = false;
};
```

### 5.2. GalleryControlStation.cpp

```cpp
#include "GalleryControlStation.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "GameFramework/Controller.h"

AGalleryControlStation::AGalleryControlStation()
{
    PrimaryActorTick.bCanEverTick = false;

    AutoPossessPlayer = EAutoReceiveInput::Disabled;
    AutoPossessAI = EAutoPossessAI::Disabled;

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;

    StationRoot =
        CreateDefaultSubobject<USceneComponent>(TEXT("StationRoot"));
    SetRootComponent(StationRoot);

    Visual =
        CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Visual"));
    Visual->SetupAttachment(StationRoot);
    Visual->SetRelativeLocation(FVector(0.0, 0.0, 80.0));
    Visual->SetMobility(EComponentMobility::Movable);
    Visual->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Visual->SetGenerateOverlapEvents(false);

    StationCamera =
        CreateDefaultSubobject<UCameraComponent>(TEXT("StationCamera"));
    StationCamera->SetupAttachment(StationRoot);
    StationCamera->SetRelativeLocation(FVector(-350.0, 0.0, 170.0));
    StationCamera->SetRelativeRotation(FRotator(-14.0, 0.0, 0.0));
    StationCamera->bUsePawnControlRotation = false;
    StationCamera->FieldOfView = 70.0f;
}

void AGalleryControlStation::BeginPlay()
{
    Super::BeginPlay();

    DialStep = 0;
    bControlOpen = true;

    if (IsValid(Visual))
    {
        Visual->SetRelativeRotation(FRotator::ZeroRotator);
    }
}

bool AGalleryControlStation::IsControlReady() const
{
    return bControlOpen
        && HasActorBegunPlay()
        && !IsActorBeingDestroyed()
        && !StationId.IsNone();
}

bool AGalleryControlStation::TryTurn(
    AController* Requester,
    int32 Direction)
{
    if (!IsInGameThread()
        || !HasAuthority()
        || !IsControlReady()
        || !IsValid(Requester)
        || GetController() != Requester
        || (Direction != -1 && Direction != 1)
        || !IsValid(Visual))
    {
        return false;
    }

    DialStep = (DialStep + Direction + 24) % 24;
    const float Yaw = static_cast<float>(DialStep * 15);

    Visual->SetRelativeRotation(FRotator(0.0f, Yaw, 0.0f));
    return true;
}

void AGalleryControlStation::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bControlOpen = false;
    Super::EndPlay(EndPlayReason);
}
```

Nấc và visual cùng được cập nhật trong một đoạn đồng bộ, không phát callback tùy ý giữa hai bước. `TryTurn` không có quyền tự nhận requester bằng `Possess`. Nếu caller không khớp, đó là yêu cầu bị từ chối chứ không phải tín hiệu để Pawn tự chuyển người điều khiển.

Quầy không bind input, không gọi `EnableInput` và không có Tick. Việc không còn được possess không đòi hỏi dừng timer nào trong fixture, vì không có timer. Nếu thêm animation, âm thanh hoặc job nền, phải định nghĩa riêng chúng tiếp tục hay dừng khi rời quầy.

### 5.3. GallerySwapController.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "GallerySwapController.generated.h"

class AGalleryControlStation;
class ACameraActor;

UCLASS()
class GALLERYSWAPLAB_API AGallerySwapController
    : public APlayerController
{
    GENERATED_BODY()

public:
    AGallerySwapController();

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool ConfigureStations(
        AGalleryControlStation* InA,
        AGalleryControlStation* InB,
        ACameraActor* InLobbyCamera);

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool SelectStation(int32 Slot);

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool ReleaseStation();

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool TurnCurrent(int32 Direction);

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool PreviewStation(int32 Slot);

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool ReturnViewToCurrent();

    UFUNCTION(BlueprintPure, Category = "Gallery")
    FString DescribeState() const;

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    void PrintState();

protected:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CanIssue(FString& OutReason) const;
    bool IsRegistered(const APawn* Pawn) const;
    bool IsUsableTarget(const AGalleryControlStation* Target) const;
    AGalleryControlStation* ResolveSlot(int32 Slot) const;

    void ShowView(AActor* Target);
    void ShowLobbyIfPossible();
    bool Finish(bool bAccepted, const TCHAR* Reason);

    void HandleSelectA();
    void HandleSelectB();
    void HandleRelease();
    void HandleLeft();
    void HandleRight();
    void HandlePreviewB();
    void HandleReturnView();

    UPROPERTY(Transient)
    TObjectPtr<AGalleryControlStation> StationA;

    UPROPERTY(Transient)
    TObjectPtr<AGalleryControlStation> StationB;

    UPROPERTY(Transient)
    TObjectPtr<ACameraActor> LobbyCamera;

    UPROPERTY(VisibleInstanceOnly, Transient, Category = "Gallery")
    FString LastOperation = TEXT("NOT_CONFIGURED");

    bool bConfigured = false;
    bool bTransitionInProgress = false;
    bool bControlFault = false;
    bool bEndingPlay = false;
};
```

### 5.4. GallerySwapController.cpp: input và đăng ký phạm vi

Tệp này được trình bày theo hai phần để dễ đọc. Khi tích hợp, ghép nguyên vẹn cả hai phần vào **cùng một** `GallerySwapController.cpp`; không tạo hai translation unit định nghĩa lại cùng lớp.

```cpp
#include "GallerySwapController.h"

#include "GalleryControlStation.h"
#include "Camera/CameraActor.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/InputComponent.h"
#include "Engine/World.h"
#include "InputCoreTypes.h"
#include "Templates/UnrealTemplate.h"

AGallerySwapController::AGallerySwapController()
{
    bAutoManageActiveCameraTarget = false;
    bShowMouseCursor = false;
}

void AGallerySwapController::BeginPlay()
{
    Super::BeginPlay();

    if (IsLocalController())
    {
        FInputModeGameOnly Mode;
        SetInputMode(Mode);
    }
}

void AGallerySwapController::SetupInputComponent()
{
    Super::SetupInputComponent();

    if (!IsValid(InputComponent))
    {
        return;
    }

    InputComponent->BindKey(
        EKeys::One, IE_Pressed,
        this, &AGallerySwapController::HandleSelectA);
    InputComponent->BindKey(
        EKeys::Two, IE_Pressed,
        this, &AGallerySwapController::HandleSelectB);
    InputComponent->BindKey(
        EKeys::Zero, IE_Pressed,
        this, &AGallerySwapController::HandleRelease);
    InputComponent->BindKey(
        EKeys::Left, IE_Pressed,
        this, &AGallerySwapController::HandleLeft);
    InputComponent->BindKey(
        EKeys::Right, IE_Pressed,
        this, &AGallerySwapController::HandleRight);
    InputComponent->BindKey(
        EKeys::V, IE_Pressed,
        this, &AGallerySwapController::HandlePreviewB);
    InputComponent->BindKey(
        EKeys::C, IE_Pressed,
        this, &AGallerySwapController::HandleReturnView);
    InputComponent->BindKey(
        EKeys::P, IE_Pressed,
        this, &AGallerySwapController::PrintState);
}

bool AGallerySwapController::CanIssue(FString& OutReason) const
{
    OutReason.Reset();

    if (!IsInGameThread())
    {
        OutReason = TEXT("WRONG_THREAD");
        return false;
    }

    if (bEndingPlay || !IsValid(GetWorld()))
    {
        OutReason = TEXT("CONTROLLER_ENDING");
        return false;
    }

    if (!HasAuthority()
        || !IsLocalController()
        || GetWorld()->GetNetMode() != NM_Standalone)
    {
        OutReason = TEXT("STANDALONE_LOCAL_AUTHORITY_REQUIRED");
        return false;
    }

    if (bTransitionInProgress)
    {
        OutReason = TEXT("TRANSITION_REENTRANT");
        return false;
    }

    return true;
}

bool AGallerySwapController::ConfigureStations(
    AGalleryControlStation* InA,
    AGalleryControlStation* InB,
    ACameraActor* InLobbyCamera)
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    if (bConfigured)
    {
        const bool bSame =
            StationA.Get() == InA
            && StationB.Get() == InB
            && LobbyCamera.Get() == InLobbyCamera;

        return Finish(
            bSame,
            bSame ? TEXT("CONFIGURATION_ALREADY_SET")
                  : TEXT("RECONFIGURE_FORBIDDEN"));
    }

    if (!IsValid(InA)
        || !IsValid(InB)
        || !IsValid(InLobbyCamera)
        || InA == InB
        || InA->GetWorld() != GetWorld()
        || InB->GetWorld() != GetWorld()
        || InLobbyCamera->GetWorld() != GetWorld()
        || InA->GetStationId().IsNone()
        || InB->GetStationId().IsNone()
        || InA->GetStationId() == InB->GetStationId())
    {
        return Finish(false, TEXT("INVALID_CONFIGURATION"));
    }

    if (GetPawn() != nullptr)
    {
        return Finish(false, TEXT("UNEXPECTED_INITIAL_PAWN"));
    }

    StationA = InA;
    StationB = InB;
    LobbyCamera = InLobbyCamera;
    bConfigured = true;
    bControlFault = false;

    ShowLobbyIfPossible();
    return Finish(true, TEXT("CONFIGURED"));
}

bool AGallerySwapController::IsRegistered(const APawn* Pawn) const
{
    return Pawn != nullptr
        && (Pawn == StationA.Get() || Pawn == StationB.Get());
}

AGalleryControlStation*
AGallerySwapController::ResolveSlot(int32 Slot) const
{
    if (!bConfigured)
    {
        return nullptr;
    }

    if (Slot == 0)
    {
        return StationA.Get();
    }

    if (Slot == 1)
    {
        return StationB.Get();
    }

    return nullptr;
}

bool AGallerySwapController::IsUsableTarget(
    const AGalleryControlStation* Target) const
{
    return IsValid(Target)
        && Target->GetWorld() == GetWorld()
        && Target->IsControlReady();
}

void AGallerySwapController::ShowView(AActor* Target)
{
    if (IsValid(Target))
    {
        SetViewTargetWithBlend(
            Target, 0.0f, VTBlend_Linear, 0.0f, false);
    }
}

void AGallerySwapController::ShowLobbyIfPossible()
{
    if (IsValid(LobbyCamera)
        && LobbyCamera->GetWorld() == GetWorld())
    {
        ShowView(LobbyCamera.Get());
    }
}
```

Đăng ký chỉ xác nhận cặp tham chiếu và cấu hình, không đòi thứ tự BeginPlay cụ thể giữa Level Blueprint và từng quầy. Việc chọn quầy được gọi bằng phím sau đó; `IsControlReady` sẽ từ chối một target chưa sẵn sàng. Không thêm Delay cố định chỉ để giả định rằng mọi Actor đã khởi động xong.

`CanIssue` là tiền điều kiện của các API chạy trên game thread. Các hàm UObject của fixture vẫn là API game-thread; không gọi chúng từ task nền để “thử” nhánh sai luồng. Một kiểm tra đầu hàm không tự biến phần log hay mọi truy cập UObject thành thread-safe.

### 5.5. GallerySwapController.cpp: chuyển quyền và quan sát

```cpp
bool AGallerySwapController::SelectStation(int32 Slot)
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    if (!bConfigured)
    {
        return Finish(false, TEXT("NOT_CONFIGURED"));
    }

    if (bControlFault)
    {
        return Finish(false, TEXT("FAULT_REQUIRES_RELEASE"));
    }

    AGalleryControlStation* Target = ResolveSlot(Slot);
    if (!IsUsableTarget(Target))
    {
        return Finish(false, TEXT("INVALID_OR_NOT_READY_TARGET"));
    }

    AController* ExistingController = Target->GetController();
    if (ExistingController != nullptr && ExistingController != this)
    {
        return Finish(false, TEXT("TARGET_OCCUPIED"));
    }

    APawn* Previous = GetPawn();
    if (Previous != nullptr && !IsRegistered(Previous))
    {
        return Finish(false, TEXT("UNREGISTERED_CURRENT_PAWN"));
    }

    if (Previous == Target && Target->GetController() == this)
    {
        ShowView(Target);
        return Finish(true, TEXT("ALREADY_CONTROLLING"));
    }

    TGuardValue<bool> Guard(bTransitionInProgress, true);
    Possess(Target);

    if (!IsUsableTarget(Target)
        || GetPawn() != Target
        || Target->GetController() != this)
    {
        bControlFault = true;
        ShowLobbyIfPossible();
        return Finish(false, TEXT("POSSESSION_POSTCONDITION_FAILED"));
    }

    ShowView(Target);
    return Finish(true, TEXT("SWITCHED"));
}

bool AGallerySwapController::ReleaseStation()
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    if (!bConfigured)
    {
        return Finish(false, TEXT("NOT_CONFIGURED"));
    }

    APawn* Previous = GetPawn();
    if (Previous != nullptr && !IsRegistered(Previous))
    {
        return Finish(false, TEXT("UNREGISTERED_CURRENT_PAWN"));
    }

    TGuardValue<bool> Guard(bTransitionInProgress, true);

    if (Previous != nullptr)
    {
        UnPossess();
    }

    if (GetPawn() != nullptr
        || (IsValid(Previous) && Previous->GetController() == this))
    {
        bControlFault = true;
        ShowLobbyIfPossible();
        return Finish(false, TEXT("RELEASE_POSTCONDITION_FAILED"));
    }

    bControlFault = false;
    ShowLobbyIfPossible();
    return Finish(true, TEXT("RELEASED"));
}

bool AGallerySwapController::TurnCurrent(int32 Direction)
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    if (!bConfigured || bControlFault)
    {
        return Finish(false, TEXT("NO_USABLE_CONTROL_SESSION"));
    }

    AGalleryControlStation* Current =
        Cast<AGalleryControlStation>(GetPawn());

    if (!IsRegistered(Current)
        || !IsUsableTarget(Current)
        || Current->GetController() != this)
    {
        return Finish(false, TEXT("NO_CURRENT_STATION"));
    }

    const bool bTurned = Current->TryTurn(this, Direction);
    return Finish(
        bTurned,
        bTurned ? TEXT("TURNED") : TEXT("TURN_REJECTED"));
}

bool AGallerySwapController::PreviewStation(int32 Slot)
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    if (bControlFault)
    {
        return Finish(false, TEXT("FAULT_REQUIRES_RELEASE"));
    }

    AGalleryControlStation* Target = ResolveSlot(Slot);
    if (!IsUsableTarget(Target))
    {
        return Finish(false, TEXT("INVALID_OR_NOT_READY_TARGET"));
    }

    ShowView(Target);
    return Finish(true, TEXT("VIEW_ONLY"));
}

bool AGallerySwapController::ReturnViewToCurrent()
{
    FString Reason;
    if (!CanIssue(Reason))
    {
        return Finish(false, *Reason);
    }

    AGalleryControlStation* Current =
        Cast<AGalleryControlStation>(GetPawn());

    if (bControlFault
        || !IsRegistered(Current)
        || !IsUsableTarget(Current)
        || Current->GetController() != this)
    {
        return Finish(false, TEXT("NO_CURRENT_STATION"));
    }

    ShowView(Current);
    return Finish(true, TEXT("VIEW_RETURNED"));
}

bool AGallerySwapController::Finish(
    bool bAccepted,
    const TCHAR* Reason)
{
    LastOperation = Reason;

    UE_LOG(
        LogTemp, Display,
        TEXT("[GallerySwap] Accepted=%d %s"),
        bAccepted ? 1 : 0,
        *DescribeState());

    return bAccepted;
}

FString AGallerySwapController::DescribeState() const
{
    const APawn* Current = GetPawn();
    const AActor* View = GetViewTarget();

    const FString PawnName =
        IsValid(Current) ? Current->GetName() : TEXT("None");
    const FString ViewName =
        IsValid(View) ? View->GetName() : TEXT("None");

    const int32 AStep =
        IsValid(StationA) ? StationA->GetDialStep() : -1;
    const int32 BStep =
        IsValid(StationB) ? StationB->GetDialStep() : -1;

    return FString::Printf(
        TEXT("Op=%s Pawn=%s View=%s A=%d B=%d Fault=%d"),
        *LastOperation,
        *PawnName,
        *ViewName,
        AStep,
        BStep,
        bControlFault ? 1 : 0);
}

void AGallerySwapController::PrintState()
{
    UE_LOG(
        LogTemp, Display,
        TEXT("[GallerySwap] %s"),
        *DescribeState());
}

void AGallerySwapController::HandleSelectA()
{
    SelectStation(0);
}

void AGallerySwapController::HandleSelectB()
{
    SelectStation(1);
}

void AGallerySwapController::HandleRelease()
{
    ReleaseStation();
}

void AGallerySwapController::HandleLeft()
{
    TurnCurrent(-1);
}

void AGallerySwapController::HandleRight()
{
    TurnCurrent(1);
}

void AGallerySwapController::HandlePreviewB()
{
    PreviewStation(1);
}

void AGallerySwapController::HandleReturnView()
{
    ReturnViewToCurrent();
}

void AGallerySwapController::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    bConfigured = false;

    StationA = nullptr;
    StationB = nullptr;
    LobbyCamera = nullptr;

    Super::EndPlay(EndPlayReason);
}
```

`TGuardValue` ở đây chỉ ngăn các API chuyển quyền của chính ứng dụng tái nhập trong lời gọi đồng bộ. Header Epic công bố cho kiểu này là `Templates/UnrealTemplate.h`. Guard khôi phục cờ khi thoát scope C++ bình thường; không tạo khóa liên luồng, không tuần tự hóa RPC và không là lời hứa rollback sau crash. [TGuardValue — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/Templates/TGuardValue?application_version=5.5)

`Finish` ghi trạng thái thật để điều tra, không suy “camera đã tới B” từ mỗi mã `SWITCHED` mà bỏ qua view target thực. Tên instance engine có thể có hậu tố và khác Editor Label; khi đối chiếu dùng đúng các instance đã đăng ký, không đòi chuỗi tên tuyệt đối cố định.

### 5.6. GallerySwapGameMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GallerySwapGameMode.generated.h"

UCLASS()
class GALLERYSWAPLAB_API AGallerySwapGameMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGallerySwapGameMode();
};
```

### 5.7. GallerySwapGameMode.cpp

```cpp
#include "GallerySwapGameMode.h"

#include "GallerySwapController.h"

AGallerySwapGameMode::AGallerySwapGameMode()
{
    PlayerControllerClass = AGallerySwapController::StaticClass();
    DefaultPawnClass = nullptr;
}
```

GameMode này cố ý không yêu cầu engine tạo một Default Pawn để thay cho hai quầy đặt sẵn. Việc chưa có Pawn lúc khởi đầu là một trạng thái được thiết kế. Nếu template hoặc lớp dẫn xuất vẫn tạo một Pawn khác, `ConfigureStations` từ chối bằng `UNEXPECTED_INITIAL_PAWN`; không âm thầm hủy đối tượng không thuộc fixture.

Epic mô tả `SpawnDefaultPawnFor` là một điểm trong quy trình restart để tạo Pawn mặc định. Hai quầy của bài không do quy trình đó tạo. Khi tích hợp vào GameMode tùy biến, phải rà cả override restart/spawn thay vì chỉ nhìn một giá trị Details. [SpawnDefaultPawnFor — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/SpawnDefaultPawnFor?application_version=5.5)

Không gắn GameMode thử nghiệm này vào map sản phẩm đang có logic respawn. Việc đặt `DefaultPawnClass=nullptr` có thể tạo cảnh báo liên quan thiếu Pawn mặc định trong quá trình khởi đầu; cần ghi lại cảnh báo thật và xác nhận Controller, input cùng đăng ký vẫn đáp ứng hợp đồng. Bài không coi một warning dự đoán là một log đã thu được, cũng không yêu cầu tắt toàn bộ logging để giấu lỗi cấu hình.

### 5.8. Bàn giao sản phẩm và nhánh dừng

Bộ sản phẩm đầu-cuối gồm sáu tệp trên, dependency của module, map `L_GalleryPossession` với A/B/Lobby, graph đăng ký ở mục 6.2 và biên bản riêng cho S0–S8 cùng C0–C4. Đầu vào baseline là A/B nấc 0, một Controller local authority ở Standalone, không Pawn ban đầu; đầu ra cuối S8 phải là Pawn B, view B, nấc 2/23 và fault false. Đây là bộ mã cùng oracle để tích hợp, không phải sáu tệp đã được biên dịch hoặc asset đã được tạo sẵn trong Unreal.

Sáu lựa chọn ở mục 8 giải thích các đánh đổi của cùng sản phẩm: registry giới hạn đích, Controller giữ input sau release, requester gate bảo vệ API Pawn, camera có tuyến riêng, fault không giả rollback và giữ nguyên instance để giữ nấc. Không đổi một lựa chọn mà bỏ qua hệ quả của lựa chọn khác. Chẳng hạn, nếu hủy A khi rời quầy thì S5 không còn chứng minh quay lại đúng A cũ; nếu chỉ đổi view trong Select thì S3 không còn là chuyển quyền.

**Ngoại lệ cần bàn giao rõ:** `ConfigureStations` từ chối Pawn ban đầu ngoài thiết kế, không tự hủy Pawn đó để hợp thức hóa cấu hình. Chọn slot sai hoặc target bị chiếm bị chặn trước `Possess`; lỗi hậu điều kiện xảy ra sau lời gọi lại đưa router vào fault, có thể đã có side effect engine. Không gộp hai loại thất bại thành cam kết “mọi lỗi đều giữ nguyên Pawn cũ”. Nếu source ngoài đã đưa current Pawn ra ngoài registry, release cũng từ chối chạm vào nó: dừng ca, giữ snapshot và sửa nguồn tranh quyền thay vì bấm lặp để chiếm lại.

View Lobby là một cố gắng khi camera còn hợp lệ, không là bảo đảm camera đã đổi và càng không là rollback possession. Muốn nhận ca phục hồi đạt, cần thu hậu điều kiện của chính `ReleaseStation`, rồi gửi một yêu cầu chọn mới hợp lệ; một dòng `RELEASED` không thay việc đối chiếu cặp Controller–Pawn cùng view. EndPlay chỉ kết thúc phạm vi của fixture theo luồng engine; không dùng tham chiếu instance của lượt cũ để chạy lại ca mới.

## 6. Dựng level và đăng ký

### 6.1. Nội dung tối thiểu

1. Tạo map thử `L_GalleryPossession`, áp dụng `GallerySwapGameMode`.
2. Đặt PlayerStart và CameraActor nhìn được toàn phòng làm Lobby.
3. Đặt hai GalleryControlStation, Editor Label gợi ý Station_A/B; đặt StationId A/B khác nhau.
4. Kiểm tra Auto Possess Player/AI đều Disabled.
5. Nếu cần hình ảnh, tạo Blueprint con chỉ gán engine cube cho Visual; không thêm input hay logic tự Possess.
6. Phân biệt hai cube bằng màu/scale. Không dùng hình đối xứng làm bằng chứng duy nhất cho 15 độ.
7. Play standalone với một local player; không lấy Simulate làm bằng chứng input PlayerController.

Sửa camera/mesh quá lớn trước khi nghiệm thu; không đổi possession để chữa việc camera nằm trong mô hình.

### 6.2. Graph đăng ký

Level Blueprint giữ tham chiếu trực tiếp hai quầy/camera:

```text
BeginPlay -> Get Player Controller (0)
          -> Cast GallerySwapController
          -> ConfigureStations(A, B, Lobby)
          -> Branch: thành công / PrintState nếu lỗi
```

Index 0 chỉ đúng phạm vi một local player này, không là identity người gửi trên server. Không chọn quầy ngay trong BeginPlay: bấm 1/2 sau khởi đầu. Automation cần tín hiệu readiness thật, không Delay cố định theo giây.

Graph và source là artifact để tích hợp, chưa có file uasset hoặc phiên PIE được tạo. Cast lỗi thì dừng kiểm tra GameMode/Controller, chưa có điều kiện kết luận Possess lỗi.

### 6.3. Tách lỗi input

Trước khi thu log, viewport phải nhận phím, không có widget modal giữ input, đúng Controller class, đầu lượt Pawn=None/View=Lobby. Không có automation khác đồng thời chỉnh nấc.

Handler chưa chạy là lỗi focus/binding/configuration cần điều tra trước. Có thể dùng graph gọi API để tách tuyến, nhưng ghi rõ cách kích hoạt. Mỗi ca dùng fixture mới hoặc state đầu đã ghi, không cộng ca độc lập.

## 7. Đối chiếu từng bước, không chỉ nhìn ảnh

### 7.1. Kịch bản nền S0–S8

Bắt đầu một lượt mới, A và B cùng nấc 0. Tên Pawn/View trong bảng là vai trò của đúng instance, không phải chuỗi log cố định.

| Mốc | Hành động | Pawn của Controller | Controller của quầy liên quan | View target | A/B |
| --- | --- | --- | --- | --- | --- |
| S0 | Đăng ký xong | None | A/B đều None | Lobby | 0/0 |
| S1 | Chọn A bằng `1` | A | A là người xem, B None | A | 0/0 |
| S2 | Phải hai lần | A | Không đổi | A | 2/0 |
| S3 | Chọn B bằng `2` | B | A None, B là người xem | B | 2/0 |
| S4 | Trái một lần | B | Không đổi | B | 2/23 |
| S5 | Chọn A bằng `1` | A | A là người xem, B None | A | 2/23 |
| S6 | Rời bằng `0` | None | A/B đều None | Lobby | 2/23 |
| S7 | Phải khi không có Pawn | None | Không đổi | Lobby | 2/23 |
| S8 | Chọn B bằng `2` | B | B là người xem | B | 2/23 |

S7 phải bị từ chối; không có lý do để tự chọn A hoặc tự tạo một Pawn. S8 chứng minh lệnh chọn vẫn có nơi xử lý sau UnPossess. Nếu đặt toàn bộ phím trong quầy cũ, đây là mốc thường bộc lộ vấn đề thiết kế input.

Các phép tính:

- Sau hai lần phải từ 0: `(0+1+24)%24=1`, rồi `2`.
- Trái từ 0: `(0-1+24)%24=23`, tương ứng 345 độ theo nấc của fixture.
- Chọn hoặc rời không gọi `TryTurn`, nên không thay đổi nấc.
- A vẫn là cùng instance ở S2 và S5; giữ nấc không chứng minh đã triển khai save game.

### 7.2. Kịch bản camera C0–C4

Dùng một lượt độc lập:

| Mốc | Hành động | Pawn | View | A/B |
| --- | --- | --- | --- | --- |
| C0 | Chọn A | A | A | 0/0 |
| C1 | Bấm `V` xem trước B | A | B | 0/0 |
| C2 | Phải một lần | A | B | 1/0 |
| C3 | Bấm `C` | A | A | 1/0 |
| C4 | Bấm `2` | B | B | 1/0 |

Nếu C2 làm B tăng nấc, đường input đang dùng view target làm đối tượng điều khiển hoặc có một nguồn lệnh thứ hai ngoài source của bài. Đừng “sửa” oracle thành B=1 chỉ để khớp hình ảnh đang thấy.

Ngược lại, nhìn B trong C1 mà nhãn UI ghi “đang điều khiển A” là đúng theo hợp đồng. Sản phẩm nên dùng hai nhãn khác nhau: “Điều khiển” và “Đang xem”. Nếu thiết kế không muốn cho xem trước khi vẫn điều khiển A, hãy đổi chính sách input trong lúc preview; không gọi đó là yêu cầu bắt buộc của possession.

### 7.3. Các ca từ chối độc lập

| Ca | Điều kiện / lệnh | Kỳ vọng ứng dụng |
| --- | --- | --- |
| R01 | Chưa Configure, gọi SelectStation(0) | False, NOT_CONFIGURED, không possession |
| R02 | Configure với cùng instance cho A/B | False, INVALID_CONFIGURATION |
| R03 | Configure với ID rỗng hoặc trùng | False, không giữ cấu hình nửa vời |
| R04 | Đang A, gọi SelectStation(8) | False; A và nấc không đổi |
| R05 | Đang A, gọi TurnCurrent(2) | False; không tăng hai nấc |
| R06 | Gọi lại SelectStation(0) khi đang A | True, ALREADY_CONTROLLING; đưa view lại A |
| R07 | Gọi ReleaseStation hai lần | Cả hai về trạng thái không Pawn; không tạo lại đối tượng |
| R08 | Có một Controller thử nghiệm khác giữ B | Chọn B bị TARGET_OCCUPIED; không chủ động lấy B |
| R09 | Map áp dụng GameMode sinh Pawn ngoài danh sách | Configure bị UNEXPECTED_INITIAL_PAWN |
| R10 | PIE client/network thay vì standalone | API từ chối phạm vi, không được coi là lỗi replication |

R08 là ca dựng điều kiện bằng công cụ kiểm tra trong project thử nghiệm, không phải yêu cầu thêm AI vào artifact nền. Nếu chưa dựng được Controller thứ hai có quan hệ thật với B, giữ ca ở NOT RUN. Không chỉ gán một biến có tên “Busy” rồi báo đã kiểm tra cạnh engine.

Một target bị destroy hoặc ra khỏi World cần được kiểm tra bằng một ca riêng, sau đó chỉ đọc các tham chiếu qua kiểm tra hợp lệ. Không giữ raw pointer cũ để gọi `GetName` hoặc `GetController` sau destruction nhằm “xem thử nó còn chạy không”.

### 7.4. Phiếu bằng chứng chưa chạy

```json
{
  "case": "S0-S8",
  "enginePatchBuild": null,
  "target": "Development Editor",
  "netMode": "Standalone",
  "localPlayers": 1,
  "map": "L_GalleryPossession",
  "gameMode": "GallerySwapGameMode",
  "controller": "GallerySwapController",
  "inputs": "Configure; 1; Right; Right; 2; Left; 1; 0; Right; 2",
  "expectedFinal": {
    "pawnRole": "B",
    "viewRole": "B",
    "aStep": 2,
    "bStep": 23,
    "controlFault": false
  },
  "evidence": {
    "uhtBuild": "NOT RUN",
    "levelConfiguration": "NOT RUN",
    "inputDelivery": "NOT RUN",
    "possessionPairs": "NOT RUN",
    "dialValues": "NOT RUN",
    "observedFinal": null
  }
}
```

`null` là chưa có dữ liệu quan sát, không phải engine đã trả null cho Pawn. Chỉ điền observed khi có log của đúng lượt chạy. Một ảnh camera B không thay cho log cặp Controller–Pawn ở từng mốc.

Nếu UHT/build chưa đạt, các cổng runtime vẫn NOT RUN. Nếu cast Controller không đạt, chưa có điều kiện chạy S1. Nếu một assertion ở S3 lệch, giữ FAIL và lỗi đầu tiên, không bỏ qua S3 rồi lấy S8 để kết luận toàn ca thành công.

### 7.5. Cổng nghiệm thu không trộn kỳ vọng với bằng chứng

Ghi engine patch/build đầy đủ, target/configuration, NetMode, map, lớp runtime và cách kích hoạt từng lệnh. Bảng này là kế hoạch **chưa chạy**; các snapshot trong S/C vẫn là oracle, không phải dữ liệu quan sát.

| Cổng | Bằng chứng phải thu trong đúng lượt thử | Hiện có |
| --- | --- | --- |
| Tích hợp | Log UHT/compiler cho đủ sáu tệp, macro/dependency và Controller class thực | NOT RUN |
| Đăng ký | A/B/Lobby cùng World, ID khác nhau, không Pawn ban đầu và Configure trả đúng nhánh | NOT RUN |
| Chuyển quyền nền | S0–S8 với hai chiều possession, nấc A/B và mã kết quả tại từng mốc | NOT RUN |
| Camera độc lập | C0–C4 ghi Pawn/View riêng; C2 chỉ tăng A dù đang nhìn B | NOT RUN |
| Từ chối và phục hồi | R01–R10 theo các ca độc lập; ghi điều kiện thực tạo được, fault và hậu điều kiện release | NOT RUN |
| Kết thúc và lượt mới | Ngừng dùng các instance cũ; đăng ký đúng bộ mới rồi đối chiếu lại từ S0 | NOT RUN |

Build chưa đạt thì dừng ở cổng tích hợp, giữ lỗi đầu tiên và để các cổng runtime ở NOT RUN. Nếu không dựng được điều kiện target bị chiếm hoặc lỗi hậu điều kiện, ghi chưa có bằng chứng cho ca đó; không lấy một bool giả hoặc ảnh camera thay quan hệ engine. Một lần baseline đúng cũng không xác nhận packaged, multiplayer hay travel, vì chúng chưa thuộc fixture.

## 8. Lựa chọn thiết kế và đánh đổi

| Lựa chọn | Lý do | Giới hạn phải giữ |
| --- | --- | --- |
| Chọn slot đã đăng ký | Không quét Actor hoặc nhận Pawn tùy ý mỗi lần bấm | Streaming/nhiều quầy cần registry có quyền tham gia và gỡ đăng ký |
| Input ở một Controller | Vẫn chọn lại được khi không có Pawn | Không suy Controller sống qua mọi travel/đăng xuất |
| Validate ở Controller và requester gate ở Pawn | Một bên kiểm tra quyền chọn target, một bên kiểm tra người gửi lệnh | Kiểu C++ đúng không thay quyền; hai kiểm tra không thay nhau |
| Camera tách khỏi control | Preview không cần chiếm quầy | UI phải nói rõ “đang xem” khác “điều khiển”, hoặc khóa chỉnh khi preview theo rule |
| Fault thay rollback ngầm | Không tạo chuỗi Possess thứ hai che state sau override | Không phục hồi được mọi custom callback; target ngoài registry cần dừng tích hợp |
| Không Destroy khi đổi quầy | Giữ identity/nấc riêng của A/B | Reset khi người mới tới là rule khác, không suy từ Possess |

Nấc thuộc instance trong level này, không là hồ sơ dài hạn. Giữ A qua hai lượt chọn chưa triển khai lưu qua map hoặc process.

Override/event có thể chạy trong luồng possession. Guard chỉ chặn tái nhập các API router của mẫu; không cấm source ngoài tự gọi engine API. Fixture giả định không có một hệ khác cạnh tranh quyền. Nếu custom code đưa current Pawn ngoài registry, ReleaseStation từ chối chạm vào nó: giữ log, dừng ca và sửa nguồn cạnh tranh, không lặp phím để giành lại.

## 9. Ranh giới multiplayer

Fixture chặn net mode ngoài standalone; bỏ check không biến nó thành hệ mạng hoàn chỉnh.

Một luồng server-authoritative cần tách: input local tạo ý định; yêu cầu qua đối tượng có ownership mạng phù hợp; server tự resolve target và kiểm tra người gửi/quyền/phiên/chiếm dụng; server quyết định possession; client quan sát state tới và UI chỉ bật khi đủ dữ kiện.

Mã quầy client đưa lên không phải quyền chiếm quầy. Server không dùng PlayerController(0) làm identity người gửi. UI thấy “rảnh” không giữ chỗ; hai yêu cầu tranh một quầy cần quyết định cuối ở authority và phản hồi rõ ràng.

Check TARGET_OCCUPIED của ví dụ chưa có reservation, timeout, request ID hoặc phản hồi RPC. R08 đơn máy không chứng minh mọi race mạng đã xử lý.

Client không chờ một frame rồi mặc định mọi tham chiếu/PlayerState/UI đã tới. Có thể cần Pending, RequestedTarget, ConfirmedTarget và tín hiệu đúng phiên bản. Ảnh xem trước không chứng minh server chấp nhận; ACK cũng không chứng minh widget đã render.

Thông tin cả phòng cần biết phải nằm trong mô hình replicate phù hợp, không bắt mọi máy tìm PlayerController của người khác. Source ở đây không có RPC hay replication state của quầy; chỉ dùng để học ranh giới trước khi thiết kế chúng.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân cần kiểm tra | Cách sửa cụ thể |
| --- | --- | --- |
| Nhìn B nhưng phím xoay vẫn chỉnh A | Đã đổi view target, chưa đổi possession; có thể đúng chế độ preview | Ghi Pawn/View riêng; dùng SelectStation nếu muốn chuyển quyền, không sửa input theo camera |
| Rời quầy rồi không bấm chọn được nữa | Phím chọn chỉ được bind ở Pawn cũ | Đặt ý định chuyển quầy ở Controller hoặc một lớp input có lifetime phù hợp |
| Hai quầy cùng phản ứng | EnableInput/binding độc lập làm cả hai nhận phím | Bỏ nguồn input thừa; giữ một router và gate requester tại Pawn |
| Chọn target lỗi làm mất quầy đang dùng | UnPossess trước khi kiểm tra target | Validate trước; chỉ gọi Possess khi đủ điều kiện |
| Possess được gọi nhưng app báo thành công sai | Không kiểm tra hậu điều kiện của lời gọi void | Đối chiếu GetPawn và GetController; giữ lỗi thay vì suy từ dây exec |
| Bị chuyển lại Pawn cũ ngay sau chọn | Auto Possess, Blueprint BeginPlay hoặc hệ respawn khác cạnh tranh | Rà mọi nơi gọi Possess/UnPossess và cấu hình GameMode, không thêm Tick để giành lại |
| Nấc A bị về 0 khi quay lại | App hủy/tạo lại A hoặc reset khi possession đổi | Giữ instance, tách rule reset khỏi quan hệ điều khiển |
| Camera bị policy khác ghi đè | Auto camera management hoặc camera graph khác vẫn hoạt động | Chọn một bên chịu trách nhiệm view target; không gọi set camera ở nhiều Tick |
| 0 rồi 1 không hoạt động | Controller không nhận input, viewport/UI giữ phím hoặc đã dùng Simulate | Xác minh handler trước; đừng quy mọi lỗi cho possession |
| Client gọi chọn nhưng không đổi | Possess cần authority và fixture còn chặn net mode | Giữ mẫu standalone; thiết kế yêu cầu server riêng thay vì bỏ validation |
| Target đã kết thúc nhưng còn con trỏ | Lẫn bộ nhớ còn tồn tại với khả năng gameplay còn nhận lệnh | Kiểm tra readiness và World; không dùng IsValid một mình làm quyền tương tác |
| Debug đọc raw pointer sau Destroy | Dùng địa chỉ cũ như một handle còn hợp lệ | Ghi dữ liệu định danh trước, dùng tham chiếu được kiểm tra; không dereference để “thử” |
| Tăng Delay khiến test lúc qua lúc không | Dùng thời gian làm điều kiện sẵn sàng | Chờ tín hiệu/hậu điều kiện thật và lưu mốc; không coi chờ lâu là bằng chứng đúng |

## 11. Bài thực hành độc lập

Các bài dùng dữ kiện riêng, không nối tiếp nhau trừ khi đề nói rõ. Viết dự đoán trước rồi mới tự đối chiếu.

### Bài 1. Camera và quyền điều khiển

Đầu lượt A/B đều 0. Thực hiện: chọn A, phải ba lần, xem trước B, trái một lần, rời quầy, phải một lần. Ghi Pawn, View, nấc A/B sau từng nhóm thao tác. Lần phải cuối có hợp lệ không?

### Bài 2. Target ngoài danh sách

Một UI truyền slot 7 khi người xem đang ở B, B nấc 5, A nấc 9. Có người đề xuất “slot sai thì chọn A cho tiện”. Nêu kết quả theo hợp đồng hiện tại và hai rủi ro của đề xuất đó.

### Bài 3. Trùng binding

Một Blueprint con của mỗi quầy thêm sự kiện mũi tên phải, tăng nấc của chính mình, đồng thời source Controller vẫn giữ nguyên. Đang điều khiển A nhưng cả A/B đổi nấc. Đây có phải bằng chứng một Controller đang possess hai Pawn không? Hãy lập ba bước tìm nguyên nhân không thêm Tick.

### Bài 4. Nấc và thời hạn dữ liệu

A nấc 8. Người xem chuyển B rồi quay lại A. Sau đó map bị đóng và mở một lượt mới với hai instance mới. Dự đoán nấc A ở hai thời điểm. Cần thay đổi thiết kế nào nếu yêu cầu giữ nấc qua lượt mở map?

### Bài 5. Lỗi hậu điều kiện

Một lớp Controller dẫn xuất tùy biến từ chối target trong quá trình possession. Sau lời gọi, GetPawn không phải target. Hãy viết báo cáo ngắn phân biệt “yêu cầu đã gọi”, “quyền thực tế sau gọi”, “camera”, “cờ lỗi”. Vì sao không được ghi chắc chắn rằng Pawn cũ đã được khôi phục?

### Bài 6. Rời quầy và đăng ký

Đang không có Pawn, cấu hình A/B/Lobby đã hợp lệ. Gọi ReleaseStation hai lần rồi SelectStation(1). Dự đoán các kết quả. Nếu lần chọn cuối không có handler chạy, nơi đầu tiên phải kiểm tra là gì?

### Bài 7. Bước sang mạng

Đề xuất một bảng tối thiểu gồm thông tin client gửi, dữ liệu server tự kiểm tra và phản hồi UI cho yêu cầu chọn một quầy. Không viết RPC. Chỉ ra vì sao hình ảnh camera không làm bằng chứng chấp nhận của server.

## 12. Câu hỏi tự kiểm tra

1. PlayerController có cần bị hủy khi đổi Pawn không?
2. Quan hệ “đang nhìn” có đồng nhất với “đang điều khiển” không?
3. Vì sao Possess trả void vẫn cần kiểm tra hậu điều kiện ứng dụng?
4. Tại sao validate target phải đi trước việc bỏ quầy cũ?
5. Trong fixture, chỗ nào quyết định chỉ có slot 0/1?
6. Tại sao Pawn vẫn kiểm tra requester nếu Controller đã kiểm tra target?
7. Gọi UnPossess có đồng nghĩa Pawn bị Destroy không?
8. Vì sao input chuyển quầy nên còn hoạt động khi không có Pawn?
9. Cờ chống tái nhập có phải một mutex hay đồng bộ mạng không?
10. Một lần PIE standalone thành công đã chứng minh điều gì về multiplayer?

## 13. Đáp án và gợi ý đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Chọn A: Pawn A, View A, 0/0. Phải ba lần: Pawn A, View A, 3/0. Xem trước B: Pawn A, View B, 3/0. Trái một lần: Pawn A, View B, 2/0. Rời: Pawn None, View Lobby, 2/0. Phải cuối bị từ chối vì không có current station, nên vẫn 2/0. Đích camera không định tuyến lệnh xoay.

**Bài 2.** Slot 7 resolve ra null và bị từ chối, B vẫn là Pawn hiện hành, các nấc 9/5 giữ nguyên. Tự fallback A che lỗi caller và làm một yêu cầu không có quyền hợp lệ trở thành thao tác khác ngoài ý định. Còn có nguy cơ UI báo đã chọn slot 7 trong khi thực tế chuyển A. Muốn một default selection phải là rule riêng và có phản hồi rõ, không ngầm nhét vào nhánh lỗi.

**Bài 3.** Chưa thể kết luận Controller possess hai Pawn. Bước một ghi hai chiều GetPawn/GetController, không chỉ nhìn mesh. Bước hai tìm mọi binding và EnableInput ở cả hai Blueprint; xác nhận mỗi phím tới handler nào. Bước ba bỏ đường input riêng của quầy hoặc chuyển nó thành lệnh đi qua router có requester gate, rồi chạy lại từ fixture mới. Không thêm Tick để reset B vì đó chỉ che nguồn ghi sai.

**Bài 4.** Trong cùng level, chuyển B rồi quay lại A giữ nấc 8 vì A không được tạo lại và chọn không reset. Lượt map mới tạo A mới có BeginPlay đặt nấc 0. Muốn giữ qua map cần mô hình dữ liệu theo ID ổn định cùng lifetime phù hợp; nếu qua process còn cần persistence thật. Không giữ raw pointer của A cũ trong một lớp sống lâu rồi coi đó là save.

**Bài 5.** Báo cáo nên ghi “đã gọi Possess với target B; hậu điều kiện không khớp; ghi riêng GetPawn, GetController của target và GetViewTarget thực nhận; Fault=true; view fallback chỉ khi Lobby còn hợp lệ”. Không điền tên Pawn cũ từ trí nhớ. Override/event có thể đã có tác dụng trước nhánh lỗi, còn fixture không thực hiện giao dịch phục hồi tổng quát. Cần đối chiếu lại hoặc release có kiểm tra trước khi tiếp tục.

**Bài 6.** Hai lần release đều được chấp nhận trong cấu hình hợp lệ, GetPawn vẫn null, view Lobby và nấc không đổi. SelectStation(1) có thể nhận B nếu target còn ready và không có Controller khác. Nếu handler không chạy, kiểm tra input/focus/UI/Controller class trước. Nếu handler chạy rồi trả lỗi, đọc chính mã lỗi và trạng thái target thay vì sửa ngẫu nhiên phím.

**Bài 7.** Client có thể gửi mã quầy và mã yêu cầu theo hợp đồng. Server tự xác định người gửi, resolve target trong World/registry của mình, kiểm tra quyền, trạng thái phiên và chiếm dụng. UI có thể có Pending, Accepted/Rejected và CurrentConfirmed riêng. Camera có thể đã xem trước từ trước khi server quyết định; vì vậy ảnh không chứng minh server đã chuyển possession. Một phản hồi được nhận cũng cần được liên kết đúng mã yêu cầu, tránh áp nhầm kết quả cũ.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Trong fixture cùng một PlayerController được dùng cho nhiều lượt điều khiển nối tiếp; thay Pawn không bắt buộc thay người đưa ý định.
2. Không. View target có thể là camera sảnh hoặc B trong khi Pawn là A. Phải ghi cả hai khi debug.
3. Lời gọi không trả kết quả chấp nhận dạng bool; lớp dẫn xuất và vòng đời có thể làm trạng thái không như yêu cầu. Kiểm tra hai chiều mới cho biết cặp đang khớp theo hợp đồng.
4. Target sai phải không gây mất quầy đang dùng. Việc thả trước làm lỗi nhập liệu trở thành side effect gameplay.
5. ResolveSlot chỉ ánh xạ 0 tới A, 1 tới B, các giá trị khác ra null; đăng ký giới hạn đúng hai target trong cùng World.
6. Nó bảo vệ API của Pawn khỏi caller đi đường khác hoặc gọi nhầm. Hai cổng xác minh hai trách nhiệm, không thay thế nhau.
7. Không. UnPossess bỏ quan hệ điều khiển; Pawn và dữ liệu của nó có thể tiếp tục tồn tại.
8. Người xem cần tái nhập từ trạng thái không điều khiển quầy. Nếu phím chỉ ở Pawn cũ, đường trở lại có thể mất.
9. Không. Guard chỉ lưu/khôi phục cờ cho scope đồng bộ trên game thread. Nó không xử lý cạnh tranh nhiều luồng, mạng hoặc crash.
10. Chỉ cung cấp bằng chứng trong môi trường và các ca đã ghi. Nó chưa chứng minh RPC, server validation, replication timing, split-screen hay UI trên client.

</details>

## 14. Checklist nghiệm thu

- [ ] Chỉ đúng PlayerController class được GameMode của map tạo.
- [ ] Cặp quầy và LobbyCamera được đăng ký từ các instance cùng World.
- [ ] Auto possession và input graph không cạnh tranh với router của fixture.
- [ ] Có thể ghi riêng Pawn, Controller của target và ViewTarget.
- [ ] Target sai bị chặn trước khi gọi Possess, không làm mất quầy cũ.
- [ ] Lời gọi Possess được đối chiếu hai chiều sau khi trả về.
- [ ] Select cùng quầy không reset nấc hoặc khởi động lại phiên ngoài ý định.
- [ ] Sau UnPossess vẫn có thể dùng input Controller để chọn lại.
- [ ] Nấc mỗi quầy độc lập, các phép quay về vòng 0..23 đúng oracle.
- [ ] Ca camera xem trước chứng minh ảnh và lệnh có thể đi tới hai target khác nhau.
- [ ] Hậu điều kiện lỗi được báo đúng, không mô tả fallback camera là rollback possession.
- [ ] Ghi NOT RUN cho mọi ca chưa có bằng chứng engine thực.
- [ ] Giữ nguyên log lỗi đầu tiên khi build, đăng ký hoặc runtime không đạt.
- [ ] Không suy kết quả standalone thành hoàn thiện multiplayer hoặc lưu qua map.
- [ ] Không đọc raw pointer sau Destroy chỉ để ghi tên debug.
- [ ] Ghi rõ mọi thay đổi source, engine patch/build và cách kích hoạt input trong báo cáo.

## 15. Tài liệu tham khảo chính thức

Các nguồn sau giải thích hợp đồng của engine; fixture triển lãm, oracle và bài tập là thiết kế học tập riêng. Liên kết tài liệu không thay cho log build hoặc runtime của bộ mã trên.

1. [Controllers — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/controllers-in-unreal-engine?application_version=5.6): phân biệt Controller, Pawn và quan hệ mặc định một–một.
2. [Player Controllers — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/player-controllers-in-unreal-engine?application_version=5.6): lý do đặt ý định input ở Controller khi thay đại diện lúc chạy.
3. [AController::Possess — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AController/Possess?application_version=5.5): authority, chữ ký void và khả năng lọc ở lớp dẫn xuất.
4. [APlayerController — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5): SetupInputComponent, view target và chính sách auto camera.
5. [SetViewTargetWithBlend — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController/SetViewTargetWithBlend?application_version=5.5): tham số chuyển góc nhìn, không phải API đổi possession.
6. [APawn — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn?application_version=5.5): Controller, AutoPossessPlayer và AutoPossessAI.
7. [TGuardValue — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Core/Templates/TGuardValue?application_version=5.5): scope guard khôi phục giá trị.
8. [SpawnDefaultPawnFor — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/SpawnDefaultPawnFor?application_version=5.5): điểm tạo Pawn mặc định trong quy trình restart.

Đối chiếu header đúng engine trước khi tích hợp. Tài liệu không chứng nhận artifact đã chạy; báo cáo phải tách hợp đồng, kỳ vọng và quan sát.
