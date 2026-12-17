# Di chuyển Character và xử lý nhảy, gia tốc cùng trạng thái mặt đất

> **Trọng tâm bài học:** Một phím hướng biểu đạt ý muốn di chuyển, không phải một lệnh đặt vị trí. **Nguyên tắc cốt lõi:** Giao chuyển động cho CharacterMovement, tách yêu cầu nhảy khỏi bằng chứng đã bắt đầu nhảy và chỉ công bố dữ kiện sàn khi snapshot xác nhận nó còn có nghĩa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Gửi hướng và cường độ bằng `AddMovementInput` mà không tự tích phân vị trí hoặc ghi đè vận tốc của Character.
2. Phân biệt trục đầu vào, gia tốc hiện hành, vận tốc và giới hạn tốc độ trong một ca đi bộ.
3. Nối đủ đường bắt đầu và kết thúc yêu cầu nhảy; giải thích vì sao một yêu cầu được nhận chưa chứng minh nhân vật đã nhảy.
4. Đọc riêng Walking, Falling và thông tin walkable floor, kể cả lúc đi qua đỉnh quỹ đạo hoặc nhận sự kiện Landed.
5. Thiết kế thao tác khóa lệnh không giả rằng khóa input đã đóng băng mô phỏng.
6. Thu bằng chứng theo từng cổng: source, cấu hình, input, chuyển động và điều kiện mặt đất.

## 1. Phạm vi của phòng thử

Bài thuộc chương **Input và camera**, module Unreal Engine với Blueprint và C++. Hướng dẫn viên trong triển lãm dùng W/S/A/D để đi, Space để nhảy từ đất, L để khóa/mở lệnh và P để đọc snapshot.

**Mốc thiết kế:** UE 5.6, dự án C++ riêng `GalleryWalkLab`, một người chơi **Standalone**. API dẫn theo nhánh 5.5 được ghi rõ; khi tích hợp vẫn cần đối chiếu header và build của engine thực tế.

**Bằng chứng hiện có:** Đây là thiết kế source/graph để tự thực hành, chưa build, chạy UHT, PIE hay packaged. Bảng expected không phải log đã quan sát.

Không có root motion, AI, moving platform, ragdoll, crouch, double jump/buffer, mạng hay save game. Camera theo World; không Tick riêng viết transform/trọng lực.

`ACharacter` có cấu trúc capsule và vận động phù hợp với đại diện đi bộ. Không chọn lớp chỉ vì hình mesh giống người, rồi lại tự cộng vị trí cạnh hệ vận động có sẵn. [Characters — Epic](https://dev.epicgames.com/documentation/unreal-engine/characters-in-unreal-engine?lang=en-US)

| Chủ thể | Trách nhiệm trong mẫu |
|---|---|
| Controller Blueprint | Đọc action, định tuyến đúng Pawn, quản lý IMC |
| Character C++ | Xét hợp đồng lệnh, cung cấp snapshot theo giá trị |
| CharacterMovement | Cập nhật motion, mode và tương tác đất |
| Capsule | Hình học va chạm đi bộ |
| Camera | Quan sát; ảnh không chứng minh trạng thái mặt đất |

Giữ duy nhất một nơi mô phỏng vận động. Khi thêm một nguồn ngoài bảng này, phải đổi phạm vi và kiểm chứng tương tác riêng.

## 2. Input, gia tốc và vận tốc không đồng nghĩa

### 2.1. Hợp đồng trục

Axes.X là phải/trái theo World +Y/−Y; Axes.Y là tiến/lùi theo +X/−X. Mỗi thành phần phải hữu hạn trong [−1,1]. Sau đó kẹp độ dài vector về tối đa 1: (1,1) thành khoảng (0.7071,0.7071).

`AddMovementInput` nhận hướng World và scale cường độ, không nhận một tọa độ đích. Character xử lý phần input đã tích lũy để vận động. Không nhân vector với 360 cm/s rồi gửi API như một hệ số. [AddMovementInput — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn/AddMovementInput?application_version=5.5)

### 2.2. Đọc dữ kiện đúng mốc

| Dữ kiện | Đơn vị / vai trò | Không được suy ra |
|---|---|---|
| LastAcceptedAxes | Không thứ nguyên, intent của adapter | Vị trí đã thay đổi |
| Acceleration | cm/s², cập nhật bởi component | Luôn bằng input vừa gửi trong callback |
| Velocity | cm/s, vector ba chiều | Có input thì nhất định tiến |
| SpeedXY | Độ lớn vận tốc ngang | Bao gồm tốc độ rơi |
| CurrentMaxSpeed | Giới hạn của mode hiện hành | Lệnh buộc velocity bằng giá trị ấy |

Snapshot ngay trong callback input có thể đi trước update vận động. Ghi mốc gửi input và mốc quan sát sau update riêng. CharacterMovement dùng input khi tính acceleration và vận động theo mode; adapter không ép cập nhật bằng cách tự gọi phần mô phỏng. [CharacterMovementComponent — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5)

MaxWalkSpeed=360 không hứa mọi frame đều 360. Tường, dốc, cường độ analog, hãm và thời điểm quan sát làm kết quả khác nhau. Không còn input mà vẫn có velocity trong giai đoạn hãm là một trạng thái có nghĩa, không tự là lỗi.

## 3. Request nhảy có đầu và có cuối

### 3.1. Ba loại bằng chứng

JumpRequestsAccepted tăng khi adapter gọi Jump sau validation; ActualJumps tăng ở OnJumped; LandingEvents tăng ở Landed. Ba counter không thay thế nhau. Jump yêu cầu hành vi ở update tiếp theo, không xác nhận capsule đã rời đất ngay khi hàm trả. [ACharacter — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter?application_version=5.5)

Fixture chỉ nhận nhảy khi đúng context, đang mở lệnh, MovingOnGround, chưa giữ request và CanJump cũng đạt. Nó nghiêm hơn một số cấu hình jump engine: không buffer, không nhảy lần hai giữa không trung. Nhấn khi Falling bị từ chối; giữ tới lúc đáp không tự tạo request mới. Thả rồi nhấn lại để có Started mới.

CanJump kiểm tra điều kiện engine ngoài việc riêng adapter thấy ground. Không bỏ nó chỉ vì đã dùng một bool đất. [CanJumpInternal — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/CanJumpInternal?application_version=5.5)

### 3.2. Release không phải Undo

JumpMaxHoldTime của ca là 0.18 giây. Nối Started với request; Completed/Canceled đều đi tới StopJumping. Không gọi request từ Triggered mỗi frame.

StopJumping kết thúc yêu cầu, không teleport về sàn hay đặt Velocity.Z bằng zero. Khi so độ cao, ghi thời gian giữ và setup; không dùng công thức quỹ đạo đơn giản để nhận một jump có hold là chính xác tuyệt đối. [GetJumpMaxHoldTime — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/GetJumpMaxHoldTime?application_version=5.5)

## 4. Mặt đất không phải Velocity.Z bằng zero

Ở gần đỉnh quỹ đạo, Velocity.Z có thể gần 0 nhưng Character vẫn Falling. Mesh chân trông chạm nền hoặc một trace có hit cũng chưa thay thế được hợp đồng walkable floor của movement component.

Snapshot chỉ công bố floor khi IsMovingOnGround và CurrentFloor.IsWalkableFloor cùng đạt. Ngoài trường hợp ấy, cờ bHasWalkableFloor=false; normal/distance zero là mặc định **không có dữ liệu**, không phải sàn ngang đã xác nhận.

Một mốc dễ hiểu nhầm là Landed: tài liệu Epic nêu mode vẫn Falling trong callback này và velocity là giá trị ở thời điểm hạ cánh. Vì thế mẫu chụp trước Super, rồi ghi mode-change riêng; không assert Landed phải có Ground=true. [Landed — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/Landed?application_version=5.5)

CurrentFloor thuộc quá trình xử lý đất; struct còn giá trị không cho phép dùng cache ấy làm quan sát hiện tại trong Falling. Caller không tự gọi MoveAlongFloor để sửa snapshot hoặc thay phần cập nhật của component. [MoveAlongFloor — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/MoveAlongFloor?application_version=5.5)

## 5. Sản phẩm mẫu: hướng dẫn viên đi bộ trong triển lãm

### 5.1. Cấu hình nền

| Thông số | Giá trị của fixture | Ý nghĩa học tập |
|---|---:|---|
| Capsule radius / half height | 34 / 88 cm | Tách va chạm khỏi mesh |
| MaxWalkSpeed | 360 cm/s | Giới hạn đi bộ của ca |
| MaxAcceleration | 720 cm/s² | Quan sát tăng tốc trên sàn trống |
| GroundFriction | 0 | Bớt biến trong phép thử nền |
| BrakingFriction | 0, tách riêng | Không trộn với hãm cố định của ca |
| BrakingDecelerationWalking | 900 cm/s² | Quan sát thả input mà không dừng tức thì |
| MinAnalogWalkSpeed | 0 | Không áp một sàn tốc độ analog khác trong ca |
| JumpZVelocity | 420 cm/s | Vận tốc nhảy được cấu hình |
| JumpMaxHoldTime | 0.18 giây | Cần đường release rõ |
| JumpMaxCount | 1 | Không double jump |
| AirControl | 0.2 | Giữ điều khiển ngang có giới hạn trong Falling |
| GravityScale | 1 | Không thêm hệ trọng lực riêng |
| MaxStepHeight | 35 cm | Mốc để tạo ca bậc thấp/cao |
| Walkable floor angle | 44° | Mốc để tạo ca dốc riêng |

Cấu hình nhằm kiểm soát biến số, không là tuning tối ưu. Sau flow nền, thay một thông số mỗi lần và ghi ca mới.

Mã xác minh các giá trị nền quan trọng trong BeginPlay. Blueprint con sửa một giá trị mà không đổi hợp đồng sẽ làm setup từ chối, không được dùng binary đó điền oracle baseline.

### 5.2. Hành vi của bốn action

| Action | Kiểu | Mapping nền | Handler |
|---|---|---|---|
| IA_GalleryMove | Axis2D | W/S/A/D | Triggered gửi input, Completed/Canceled clear intent |
| IA_GalleryJump | Bool | Space | Started request, Completed/Canceled release |
| IA_GalleryGate | Bool | L | Started đảo cổng nhận lệnh |
| IA_GalleryProbe | Bool | P | Started đọc snapshot, không sửa vận động |

Tất cả chỉ thuộc một `IMC_GalleryWalk` do Controller thử nghiệm quản lý độc quyền. Không dùng Hold trigger cho Jump trong baseline, bởi ta muốn Starts khi nhấn và đường release khi thả; thời gian giữ nhảy thuộc Character.

### 5.3. Khóa lệnh không phải đóng băng thế giới

L đặt `bAcceptingCommands=false`, xóa input đang chờ do fixture và gọi `StopJumping`. Nó **không**:

- Gọi `DisableMovement`.
- Đặt movement mode thành None.
- Gán velocity bằng zero.
- Dừng trọng lực, phanh hoặc Tick toàn World.
- Đặt pause game.

Nếu khóa lúc Falling, Character tiếp tục rơi theo mô phỏng. Nếu khóa trên đất khi còn velocity, nó hãm theo cấu hình. Đây là yêu cầu chủ đích, không phải lỗi “phím L chưa dừng người ngay”.

### 5.4. Luồng trách nhiệm

```mermaid
flowchart TD
    A["Action từ Controller đang sở hữu"] --> B{"Đúng Character và context"}
    B -->|Không| R["Từ chối và giữ sự thật"]
    B -->|Có| C{"Loại yêu cầu"}
    C -->|Move| D{"Đang nhận lệnh và giá trị hợp lệ"}
    D -->|Có| E["Kẹp độ dài rồi AddMovementInput"]
    C -->|Jump Started| F{"Ground và CanJump và chưa giữ"}
    F -->|Có| G["Đánh dấu request rồi Jump"]
    C -->|Release| H["Xóa intent hoặc StopJumping"]
    E --> I["CharacterMovement cập nhật"]
    G --> I
    I --> J["Velocity và mode mới"]
    J --> K["Snapshot có cờ floor"]
    I --> L["OnJumped hoặc Landed khi phù hợp"]
    C -->|Khóa lệnh| M["Chặn request mới và bỏ intent"]
    M --> I
    D -->|Không| R
    F -->|Không| R
```

Sơ đồ là thứ tự trách nhiệm, không hứa cùng frame. UI đọc K, không tự sửa velocity.

## 6. Chuẩn bị module và tệp

Tạo dự án C++ riêng, module minh họa GalleryWalkLab:

```text
Source/GalleryWalkLab/
  Public/GalleryWalkCharacter.h
  Private/GalleryWalkCharacter.cpp
  Public/GalleryWalkGameMode.h
  Private/GalleryWalkGameMode.cpp
```

Đổi GALLERYWALKLAB_API theo module thực; generated include ở cuối header. Bốn tệp native dùng Core, CoreUObject, Engine. Bật Enhanced Input cho asset/event Blueprint; kiểm tra lớp input mặc định phù hợp trong Project Settings. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

Không cần skeletal mesh. Nếu thêm mesh trang trí, dùng NoCollision, không physics hay root motion; capsule vẫn là collider của ca.

## 7. Character: nguồn lệnh có giới hạn và snapshot theo giá trị

### 7.1. GalleryWalkCharacter.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Character.h"
#include "GalleryWalkCharacter.generated.h"

class UCameraComponent;
class USpringArmComponent;

USTRUCT(BlueprintType)
struct FGalleryWalkSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bSetupReady = false;

    UPROPERTY(BlueprintReadOnly)
    bool bCommandContextValid = false;

    UPROPERTY(BlueprintReadOnly)
    bool bAcceptingCommands = false;

    UPROPERTY(BlueprintReadOnly)
    bool bJumpRequestHeld = false;

    UPROPERTY(BlueprintReadOnly)
    FVector2D LastAcceptedAxes = FVector2D::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector Position = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector Velocity = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    FVector Acceleration = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    float SpeedXY = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    float CurrentMaxSpeed = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    bool bMovingOnGround = false;

    UPROPERTY(BlueprintReadOnly)
    bool bFalling = false;

    UPROPERTY(BlueprintReadOnly)
    TEnumAsByte<EMovementMode> MovementMode = MOVE_None;

    UPROPERTY(BlueprintReadOnly)
    bool bHasWalkableFloor = false;

    UPROPERTY(BlueprintReadOnly)
    FVector FloorNormal = FVector::ZeroVector;

    UPROPERTY(BlueprintReadOnly)
    float FloorDistance = 0.0f;

    UPROPERTY(BlueprintReadOnly)
    int32 JumpRequestsAccepted = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 JumpRequestsRejected = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 ActualJumps = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 LandingEvents = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 ModeChanges = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bHasLandingSample = false;

    UPROPERTY(BlueprintReadOnly)
    float LastLandingVelocityZ = 0.0f;
};

UCLASS()
class GALLERYWALKLAB_API AGalleryWalkCharacter : public ACharacter
{
    GENERATED_BODY()

public:
    AGalleryWalkCharacter();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Walk")
    bool SubmitMove(FVector2D Axes, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Walk")
    void ReleaseMove();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Walk")
    bool RequestGalleryJump(FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Walk")
    void ReleaseGalleryJump();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Walk")
    bool SetCommandsEnabled(bool bEnabled, FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery|Walk")
    FGalleryWalkSnapshot ReadWalkState() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;
    virtual void UnPossessed() override;
    virtual void OnJumped_Implementation() override;
    virtual void Landed(const FHitResult& Hit) override;
    virtual void OnMovementModeChanged(
        EMovementMode PrevMovementMode,
        uint8 PreviousCustomMode = 0) override;

private:
    bool CheckCommandContext(FString& OutError) const;
    bool ValidateBaseline(FString& OutError) const;
    void ClearOwnedIntent();
    static void BumpDiagnosticCounter(int32& Counter);

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Camera")
    TObjectPtr<USpringArmComponent> CameraBoom;

    UPROPERTY(VisibleAnywhere, Category = "Gallery|Camera")
    TObjectPtr<UCameraComponent> FollowCamera;

    bool bSetupReady = false;
    bool bEndingPlay = false;
    bool bAcceptingCommands = false;
    bool bJumpRequestHeld = false;
    FVector2D LastAcceptedAxes = FVector2D::ZeroVector;

    int32 JumpRequestsAccepted = 0;
    int32 JumpRequestsRejected = 0;
    int32 ActualJumps = 0;
    int32 LandingEvents = 0;
    int32 ModeChanges = 0;
    bool bHasLandingSample = false;
    float LastLandingVelocityZ = 0.0f;
};
```

Snapshot theo giá trị; UI không có setter velocity/floor. FloorDistance zero chỉ có nghĩa khi cờ floor true. Counter chẩn đoán bão hòa ở MAX_int32, không là ID bền.

### 7.2. GalleryWalkCharacter.cpp: tạo mặc định và xác minh

```cpp
#include "GalleryWalkCharacter.h"

#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Engine/World.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryWalk, Log, All);

AGalleryWalkCharacter::AGalleryWalkCharacter()
{
    PrimaryActorTick.bCanEverTick = true;

    GetCapsuleComponent()->InitCapsuleSize(34.0f, 88.0f);

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;

    UCharacterMovementComponent* Movement = GetCharacterMovement();
    Movement->bOrientRotationToMovement = false;
    Movement->bUseControllerDesiredRotation = false;
    Movement->MaxWalkSpeed = 360.0f;
    Movement->MinAnalogWalkSpeed = 0.0f;
    Movement->MaxAcceleration = 720.0f;
    Movement->GroundFriction = 0.0f;
    Movement->bUseSeparateBrakingFriction = true;
    Movement->BrakingFriction = 0.0f;
    Movement->BrakingFrictionFactor = 0.0f;
    Movement->BrakingDecelerationWalking = 900.0f;
    Movement->JumpZVelocity = 420.0f;
    Movement->AirControl = 0.2f;
    Movement->GravityScale = 1.0f;
    Movement->MaxStepHeight = 35.0f;
    Movement->SetWalkableFloorAngle(44.0f);

    JumpMaxCount = 1;
    JumpMaxHoldTime = 0.18f;

    CameraBoom =
        CreateDefaultSubobject<USpringArmComponent>(TEXT("CameraBoom"));
    CameraBoom->SetupAttachment(GetRootComponent());
    CameraBoom->TargetArmLength = 600.0f;
    CameraBoom->SetRelativeRotation(FRotator(-35.0f, 0.0f, 0.0f));
    CameraBoom->bUsePawnControlRotation = false;
    CameraBoom->bInheritPitch = false;
    CameraBoom->bInheritYaw = false;
    CameraBoom->bInheritRoll = false;

    FollowCamera =
        CreateDefaultSubobject<UCameraComponent>(TEXT("FollowCamera"));
    FollowCamera->SetupAttachment(
        CameraBoom, USpringArmComponent::SocketName);
    FollowCamera->bUsePawnControlRotation = false;
}

bool AGalleryWalkCharacter::ValidateBaseline(FString& OutError) const
{
    OutError.Reset();

    const UCharacterMovementComponent* M = GetCharacterMovement();
    const UCapsuleComponent* C = GetCapsuleComponent();

    if (!IsValid(M) || !IsValid(C) || C->IsSimulatingPhysics())
    {
        OutError = TEXT("INVALID_MOVEMENT_OR_CAPSULE");
        return false;
    }

    const auto Near = [](float A, float B)
    {
        return FMath::IsFinite(A)
            && FMath::IsNearlyEqual(A, B, 0.001f);
    };

    const bool bNumbersMatch =
        Near(M->MaxWalkSpeed, 360.0f)
        && Near(M->MinAnalogWalkSpeed, 0.0f)
        && Near(M->MaxAcceleration, 720.0f)
        && Near(M->GroundFriction, 0.0f)
        && Near(M->BrakingFriction, 0.0f)
        && Near(M->BrakingFrictionFactor, 0.0f)
        && Near(M->BrakingDecelerationWalking, 900.0f)
        && Near(M->JumpZVelocity, 420.0f)
        && Near(M->AirControl, 0.2f)
        && Near(M->GravityScale, 1.0f)
        && Near(M->MaxStepHeight, 35.0f)
        && Near(M->GetWalkableFloorAngle(), 44.0f)
        && Near(JumpMaxHoldTime, 0.18f)
        && JumpMaxCount == 1;

    const bool bStructureMatches =
        M->bUseSeparateBrakingFriction
        && !M->bOrientRotationToMovement
        && !M->bUseControllerDesiredRotation
        && !bUseControllerRotationPitch
        && !bUseControllerRotationYaw
        && !bUseControllerRotationRoll
        && GetActorScale3D().Equals(FVector::OneVector, 0.001f)
        && Near(C->GetUnscaledCapsuleRadius(), 34.0f)
        && Near(C->GetUnscaledCapsuleHalfHeight(), 88.0f);

    if (!bNumbersMatch || !bStructureMatches)
    {
        OutError = TEXT("BASELINE_CONFIGURATION_MISMATCH");
        return false;
    }

    return true;
}

void AGalleryWalkCharacter::BeginPlay()
{
    Super::BeginPlay();

    bEndingPlay = false;
    bAcceptingCommands = false;
    ClearOwnedIntent();

    FString Error;
    bSetupReady = ValidateBaseline(Error);

    if (!bSetupReady)
    {
        UE_LOG(LogGalleryWalk, Error,
            TEXT("Setup rejected: %s"), *Error);
        return;
    }

    bAcceptingCommands = true;

    UE_LOG(LogGalleryWalk, Log,
        TEXT("Setup ready; commands allowed after valid possession"));
}

bool AGalleryWalkCharacter::CheckCommandContext(
    FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    if (!bSetupReady || bEndingPlay)
    {
        OutError = TEXT("FIXTURE_NOT_READY");
        return false;
    }

    const UWorld* World = GetWorld();
    const UCharacterMovementComponent* M = GetCharacterMovement();
    const APlayerController* PC =
        Cast<APlayerController>(GetController());

    if (!IsValid(World)
        || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("STANDALONE_GAME_WORLD_REQUIRED");
        return false;
    }

    if (!IsValid(PC)
        || !PC->IsLocalController()
        || PC->GetPawn() != this)
    {
        OutError = TEXT("CURRENT_LOCAL_CONTROLLER_REQUIRED");
        return false;
    }

    if (!IsValid(M)
        || !M->IsActive()
        || (M->MovementMode != MOVE_Walking
            && M->MovementMode != MOVE_Falling))
    {
        OutError = TEXT("UNSUPPORTED_MOVEMENT_CONTEXT");
        return false;
    }

    return true;
}

void AGalleryWalkCharacter::BumpDiagnosticCounter(int32& Counter)
{
    if (Counter < MAX_int32)
    {
        ++Counter;
    }
}
```

Constructor đặt defaults; BeginPlay xác minh instance, không giả Controller đã sẵn sàng. ValidateBaseline chưa kiểm tra mọi setting/geometry: vẫn phải ghi collision, gravity World và NetMode.

### 7.3. GalleryWalkCharacter.cpp: ý định vận động và nhảy

Thêm tiếp vào cùng tệp .cpp, không tạo một lớp trùng:

```cpp
bool AGalleryWalkCharacter::SubmitMove(
    FVector2D Axes, FString& OutError)
{
    if (!CheckCommandContext(OutError))
    {
        return false;
    }

    if (!bAcceptingCommands)
    {
        OutError = TEXT("COMMANDS_LOCKED");
        return false;
    }

    if (!FMath::IsFinite(Axes.X)
        || !FMath::IsFinite(Axes.Y)
        || FMath::Abs(Axes.X) > 1.001
        || FMath::Abs(Axes.Y) > 1.001)
    {
        OutError = TEXT("INVALID_AXIS_VALUE");
        return false;
    }

    Axes.X = FMath::Clamp(Axes.X, -1.0, 1.0);
    Axes.Y = FMath::Clamp(Axes.Y, -1.0, 1.0);

    const double Magnitude = Axes.Size();
    if (Magnitude > 1.0)
    {
        Axes /= Magnitude;
    }

    LastAcceptedAxes = Axes;

    // X of the action is right; Y of the action is forward.
    AddMovementInput(FVector::ForwardVector, Axes.Y);
    AddMovementInput(FVector::RightVector, Axes.X);

    return true;
}

void AGalleryWalkCharacter::ReleaseMove()
{
    if (!IsInGameThread() || bEndingPlay)
    {
        return;
    }

    LastAcceptedAxes = FVector2D::ZeroVector;
    ConsumeMovementInputVector();
}

bool AGalleryWalkCharacter::RequestGalleryJump(
    FString& OutError)
{
    if (!CheckCommandContext(OutError))
    {
        return false;
    }

    const auto Reject = [this, &OutError](const TCHAR* Error)
    {
        BumpDiagnosticCounter(JumpRequestsRejected);
        OutError = Error;
        return false;
    };

    if (!bAcceptingCommands)
    {
        return Reject(TEXT("COMMANDS_LOCKED"));
    }

    if (bJumpRequestHeld)
    {
        return Reject(TEXT("JUMP_REQUEST_ALREADY_HELD"));
    }

    if (!GetCharacterMovement()->IsMovingOnGround())
    {
        return Reject(TEXT("GROUND_REQUIRED_NO_JUMP_BUFFER"));
    }

    if (!CanJump())
    {
        return Reject(TEXT("ENGINE_CANNOT_JUMP_NOW"));
    }

    bJumpRequestHeld = true;
    BumpDiagnosticCounter(JumpRequestsAccepted);
    Jump();

    return true;
}

void AGalleryWalkCharacter::ReleaseGalleryJump()
{
    if (!IsInGameThread() || bEndingPlay)
    {
        return;
    }

    bJumpRequestHeld = false;
    StopJumping();
}

void AGalleryWalkCharacter::ClearOwnedIntent()
{
    LastAcceptedAxes = FVector2D::ZeroVector;
    bJumpRequestHeld = false;
    ConsumeMovementInputVector();
    StopJumping();
}

bool AGalleryWalkCharacter::SetCommandsEnabled(
    bool bEnabled, FString& OutError)
{
    if (!CheckCommandContext(OutError))
    {
        return false;
    }

    bAcceptingCommands = bEnabled;

    if (!bEnabled)
    {
        ClearOwnedIntent();
    }

    return true;
}
```

SubmitMove không nhận dt; ReleaseMove bỏ intent chưa xử lý, không hoàn tác update hay hãm velocity. Context lỗi không tăng rejected: counter chỉ đếm request đã vào đúng fixture nhưng bị luật nhảy từ chối.

Khóa chủ động cleanup, không chờ release. Mapping L/P còn để mở cổng và quan sát; phím hướng đang giữ có thể tiếp tục khi mở lại.

### 7.4. GalleryWalkCharacter.cpp: sự kiện và snapshot

```cpp
void AGalleryWalkCharacter::OnJumped_Implementation()
{
    Super::OnJumped_Implementation();

    if (!bSetupReady || bEndingPlay)
    {
        return;
    }

    BumpDiagnosticCounter(ActualJumps);

    UE_LOG(LogGalleryWalk, Log,
        TEXT("OnJumped actual=%d request=%d velocity=%s"),
        ActualJumps,
        JumpRequestsAccepted,
        *GetVelocity().ToCompactString());
}

void AGalleryWalkCharacter::Landed(const FHitResult& Hit)
{
    if (bSetupReady && !bEndingPlay)
    {
        BumpDiagnosticCounter(LandingEvents);
        bHasLandingSample = true;
        LastLandingVelocityZ = GetVelocity().Z;

        UE_LOG(LogGalleryWalk, Log,
            TEXT("Landed event=%d preSuperMode=%d velocityZ=%.2f normal=%s"),
            LandingEvents,
            static_cast<int32>(GetCharacterMovement()->MovementMode),
            LastLandingVelocityZ,
            *Hit.ImpactNormal.ToCompactString());
    }

    Super::Landed(Hit);
}

void AGalleryWalkCharacter::OnMovementModeChanged(
    EMovementMode PrevMovementMode,
    uint8 PreviousCustomMode)
{
    Super::OnMovementModeChanged(
        PrevMovementMode, PreviousCustomMode);

    if (!bSetupReady || bEndingPlay)
    {
        return;
    }

    BumpDiagnosticCounter(ModeChanges);

    UE_LOG(LogGalleryWalk, Log,
        TEXT("Mode old=%d new=%d changes=%d"),
        static_cast<int32>(PrevMovementMode),
        static_cast<int32>(GetCharacterMovement()->MovementMode),
        ModeChanges);
}

FGalleryWalkSnapshot AGalleryWalkCharacter::ReadWalkState() const
{
    FGalleryWalkSnapshot S;

    if (!IsInGameThread() || bEndingPlay)
    {
        return S;
    }

    S.bSetupReady = bSetupReady;
    S.bAcceptingCommands = bAcceptingCommands;
    S.bJumpRequestHeld = bJumpRequestHeld;
    S.LastAcceptedAxes = LastAcceptedAxes;
    S.Position = GetActorLocation();
    S.Velocity = GetVelocity();
    S.SpeedXY = static_cast<float>(S.Velocity.Size2D());
    S.JumpRequestsAccepted = JumpRequestsAccepted;
    S.JumpRequestsRejected = JumpRequestsRejected;
    S.ActualJumps = ActualJumps;
    S.LandingEvents = LandingEvents;
    S.ModeChanges = ModeChanges;
    S.bHasLandingSample = bHasLandingSample;
    S.LastLandingVelocityZ = LastLandingVelocityZ;

    FString ContextError;
    S.bCommandContextValid = CheckCommandContext(ContextError);

    const UCharacterMovementComponent* M = GetCharacterMovement();
    if (IsValid(M))
    {
        S.Acceleration = M->GetCurrentAcceleration();
        S.CurrentMaxSpeed = M->GetMaxSpeed();
        S.MovementMode = M->MovementMode;
        S.bMovingOnGround = M->IsMovingOnGround();
        S.bFalling = M->IsFalling();

        if (S.bMovingOnGround && M->CurrentFloor.IsWalkableFloor())
        {
            S.bHasWalkableFloor = true;
            S.FloorNormal = M->CurrentFloor.HitResult.ImpactNormal;
            S.FloorDistance = M->CurrentFloor.FloorDist;
        }
    }

    return S;
}

void AGalleryWalkCharacter::UnPossessed()
{
    bAcceptingCommands = false;
    ClearOwnedIntent();

    Super::UnPossessed();
}

void AGalleryWalkCharacter::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAcceptingCommands = false;
    ClearOwnedIntent();
    bEndingPlay = true;
    bSetupReady = false;

    Super::EndPlay(EndPlayReason);
}
```

Không gọi Landed tay, ghi floor hay reset velocity trong callback. BP con teleport/đổi mode là ngoài baseline. Khi phân tích, ghi riêng input callback, Landed trước Super và snapshot sau update; snapshot không là transaction với input frame trước.

## 8. GameMode: chọn một nguồn tạo Character

### 8.1. GalleryWalkGameMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryWalkGameMode.generated.h"

UCLASS()
class GALLERYWALKLAB_API AGalleryWalkGameMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryWalkGameMode();
};
```

### 8.2. GalleryWalkGameMode.cpp

```cpp
#include "GalleryWalkGameMode.h"
#include "GalleryWalkCharacter.h"

AGalleryWalkGameMode::AGalleryWalkGameMode()
{
    DefaultPawnClass = AGalleryWalkCharacter::StaticClass();
}
```

Tạo BP_GalleryWalkMode, BP_GalleryWalker và BP_GalleryWalkController từ các lớp tương ứng. Trong mode BP chọn đúng Default Pawn/Player Controller Class; đặt mode ở World Settings và lưu map.

Chỉ đặt PlayerStart, **không thêm Character Auto Possess**: GameMode là nguồn tạo duy nhất. Controller lấy Pawn đang possess để đọc, không tìm một instance khác trong Outliner.

## 9. Recipe input và level

### 9.1. Asset và mapping

Tạo bốn action ở mục 5.2. Move là Axis2D, không Hold/Tap/Chord, response curve, Scale By Delta Time hoặc dead zone cho ca bàn phím. Chọn Accumulation Behavior **Cumulative** để W/S, A/D cộng theo dấu. Đây khác lựa chọn lấy giá trị tuyệt đối cao nhất. [InputActionAccumulationBehavior — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputActionAccumulationBehavior?application_version=5.6)

| Mapping trong IMC_GalleryWalk | Modifier theo thứ tự | Đóng góp |
|---|---|---|
| Move — D | Không | (+1,0) |
| Move — A | Negate | (−1,0) |
| Move — W | Swizzle YXZ | (0,+1) |
| Move — S | Negate, Swizzle YXZ | (0,−1) |
| Jump — Space | Không | Bool |
| Gate — L | Không | Bool |
| Probe — P | Không | Bool |

Ba action Bool không đặt Hold trong baseline. Lưu asset. Thêm gamepad, context khác hoặc mapping cùng phím là ca mở rộng, không dùng oracle bàn phím thay thế.

### 9.2. Wiring có ngân sách trong BP_GalleryWalkController

Biến: CachedWalker, InputSubsystem, bRouteReady=false, bOwnsContext=false, ActivationAttempts=0 và ActivationTimer.

BeginPlay của local controller Standalone đặt timer gọi TryWire mỗi 0.05 giây:

1. Tăng attempts, GetControlledPawn của Self rồi cast BP_GalleryWalker.
2. Chỉ đi tiếp khi snapshot SetupReady và CommandContextValid đạt. Chưa có Pawn/context thì chờ tối đa 40 lần; hết ngân sách clear timer, báo SETUP_NOT_READY.
3. Setup Character bị từ chối thì dừng và sửa cấu hình ở phiên mới, không đợi defaults tự đổi.
4. Lấy Enhanced Input Local Player Subsystem của chính Controller. Nếu IMC đã do bên khác cài, báo CONTEXT_ALREADY_PRESENT, không chiếm lại.
5. Cache đúng instance/subsystem, Add IMC priority 0; đặt bOwnsContext và bRouteReady, clear timer. Baseline dùng Input Mode Game Only, không widget giữ focus.

Timer là thử lại có hạn, không chứng minh sau hai giây mọi actor đã ready. Không tìm Actor đầu tiên hoặc spawn Pawn thay thế khi wiring lỗi.

### 9.3. Định tuyến event

RouteIsValid = bRouteReady, CachedWalker hợp lệ và bằng GetControlledPawn hiện tại.

| Event | Graph gọi |
|---|---|
| Move Triggered | RouteIsValid → Vector2D value → SubmitMove; giữ bool/error |
| Move Completed/Canceled | CachedWalker hợp lệ → ReleaseMove |
| Jump Started | RouteIsValid → RequestGalleryJump; giữ bool/error |
| Jump Completed/Canceled | CachedWalker hợp lệ → ReleaseGalleryJump |
| Gate Started | RouteIsValid → snapshot → SetCommandsEnabled(!Accepting) |
| Probe Started | RouteIsValid → snapshot → LogState |

Cleanup release vẫn chạy khi cổng nhận lệnh đã khóa. Không gửi lại axes ở Controller Tick; không nối Jump Triggered hay Completed vào request. Chỉ in lỗi lặp khi reason đổi để tránh log ngập.

LogState giữ nhãn/Pawn instance, input, velocity, acceleration, SpeedXY, mode, Ground/Falling/Floor và counter. Chưa RouteReady thì ghi ROUTE_NOT_READY, không in struct mặc định như số liệu một người đang hoạt động.

### 9.4. Teardown

DeactivateRoute ở EndPlay: đặt bRouteReady=false, clear timer; nếu Walker hợp lệ gọi ReleaseMove, ReleaseGalleryJump và thử SetCommandsEnabled(false); nếu còn đúng subsystem và bOwnsContext thì gỡ **đúng IMC_GalleryWalk**, rồi bỏ cờ/cache.

Lệnh khóa cuối có thể bị từ chối khi context đã kết thúc; Character EndPlay vẫn tự dọn intent. Không ClearAllMappings. Quyền IMC là độc quyền trong fixture; bOwnsContext không là reference count nếu hai feature dùng chung asset. Khi đó cần router chủ chung.

### 9.5. Map L_GalleryWalk

Giữ một PlayerStart yaw 0, scale 1 trên sàn rộng block Pawn, không spawn lồng nền. Các tuyến riêng gồm tường block, bậc 20 cm, bậc 60 cm, ramp 20°, ramp 55° và mép xuống sàn thấp có vùng đáp rộng. Không có Walkable Slope Override, AI hoặc moving base.

Ghi transform/kích thước và collision thực của từng vật. Không trộn tường với ramp trong cùng ca. Tránh dùng đúng ngưỡng 35 cm/44° làm phép thử duy nhất: hình học capsule, hướng tiếp cận và dung sai vẫn ảnh hưởng. Mesh trang trí NoCollision, không physics/root motion; capsule giữ quyền va chạm.

## 10. Ma trận nghiệm thu

Mỗi ca bắt đầu từ phiên sạch hoặc setup riêng được ghi; không cộng dồn counter của nhiều ca. Source có guard và bảng có expected chưa phải bằng chứng runtime.

### 10.1. Đi bộ và khóa lệnh

| ID | Điều kiện / hành động | Kỳ vọng |
|---|---|---|
| M01 | Đúng setup, đã đứng sàn, P | SetupReady/ContextValid/Accepting và Ground true; floor có nghĩa |
| M02 | Giữ W trên sàn trống | LastAxes (0,1), tiến +X sau update |
| M03 | Giữ D riêng | LastAxes (1,0), tiến +Y, camera không xoay theo phím |
| M04 | W+D rồi thả | Độ dài LastAxes tối đa 1, không boost input chéo |
| M05 | W+S với Cumulative | Intent triệt tiêu; velocity còn có thể đang hãm |
| M06 | Từ đi ổn định, thả hết | Intent zero; velocity giảm theo mô phỏng |
| M07 | Đi vào tường block | Có thể có input nhưng không tiến xuyên tường |
| M08 | L khóa rồi giữ W | Không nhận Move mới; velocity cũ vẫn hãm |
| M09 | Mở lại L khi W còn giữ | Input có thể tiếp tục theo chính sách ca |
| M10 | Harness gửi (2,0) đúng context | False/INVALID_AXIS_VALUE, LastAxes không đổi |

M10 chỉ kiểm tra adapter; một lần gọi không chứng minh vận động nhiều frame hoặc thiết bị thật tạo giá trị ấy.

### 10.2. Nhảy và đất

| ID | Điều kiện / hành động | Kỳ vọng |
|---|---|---|
| J01 | Ground, nhấn rồi thả Space | Request nhận, sau update OnJumped, sau quỹ đạo Landed nếu sàn hợp lệ |
| J02 | Falling, nhấn mới Space | GROUND_REQUIRED_NO_JUMP_BUFFER, không thêm actual jump từ request |
| J03 | Gọi request lần hai cùng lượt giữ | JUMP_REQUEST_ALREADY_HELD |
| J04 | Gần đỉnh quỹ đạo | Velocity.Z gần zero chưa tạo ground/floor |
| J05 | Đi khỏi mép không nhấn Space | Falling rồi có thể Landed, không cần tăng ActualJumps |
| J06 | L khóa trên không | Clear intent/StopJumping, vẫn mô phỏng Falling |
| J07 | Landed trước Super rồi mode-change | Hai mốc không bắt buộc cùng mode |
| J08 | Khóa trên đất, nhấn Space | COMMANDS_LOCKED; mở cổng không gọi Jump thay request cũ |

Giữ Space sau request bị từ chối không tạo jump buffer. Thả rồi nhấn mới trên đất; nếu vẫn tự nhảy thì rà tuyến gọi thứ hai hoặc Triggered nối sai.

### 10.3. Hình học và setup

| ID | Ca riêng | Điều cần đối chiếu |
|---|---|---|
| G01 | Bậc 20 cm, collision đúng | Khả năng bước qua và mode/floor thực |
| G02 | Bậc 60 cm, không nhảy/ramp ẩn | Không suy MaxStepHeight=35 cho phép bước qua 60 |
| G03 | Ramp 20°, không override | Walkable dự kiến; ghi normal ở đoạn ổn định |
| G04 | Ramp 55°, không override | Ghi chặn/trượt/mode theo hình học, không định sẵn vị trí cuối |
| G05 | BP đổi MaxWalkSpeed=500 | Setup từ chối baseline |
| G06 | Capsule Simulate Physics | Setup từ chối, không cho hai chủ motion |
| G07 | Ngoài Standalone | Context từ chối, chưa nghiệm thu mạng |
| G08 | Cache không là Pawn hiện hành | Không sửa nhầm Character khác |

G01/G03 là dự đoán cần setup hợp lệ, không định lý chỉ từ độ cao/góc. Rà bề rộng, cạnh, hướng tiếp cận và collision khi oracle lệch; không sửa thuật toán trước.

### 10.4. Phiếu chứng cứ chưa chạy

```json
{
  "caseId": "J01",
  "enginePatchBuild": null,
  "targetConfiguration": null,
  "map": "L_GalleryWalk",
  "netMode": "Standalone",
  "pawnInstance": null,
  "input": {
    "action": "IA_GalleryJump",
    "pressThenRelease": true,
    "observedHoldSeconds": null
  },
  "expected": {
    "requestAccepted": true,
    "actualJumpObserved": true,
    "landingObservedIfValidFloor": true
  },
  "evidence": {
    "buildUht": "NOT RUN",
    "assetSetup": "NOT RUN",
    "inputRoute": "NOT RUN",
    "movement": "NOT RUN",
    "log": null
  }
}
```

Build lỗi thì dừng cổng runtime, giữ lỗi đầu tiên. Muốn đo quãng đường theo thời gian cần harness/clock và điều kiện riêng; thao tác giữ phím bằng tay chưa ghi thời gian không cho oracle cm chính xác.

### 10.5. Cổng nghiệm thu của đúng phiên thử

Bộ đầu ra cần giữ gồm bốn tệp native, dependency hiện có, các IA/IMC, ba Blueprint và map đã lưu theo mục 8–9, cùng hồ sơ M/J/G của đúng lượt. Ghi engine patch/build, target/configuration, NetMode, class/Pawn instance và thông số runtime thực. Chỉ đối chiếu snapshot sau khi đã xác nhận RouteReady; struct mặc định không phải một Character đứng yên đã được nghiệm thu.

| Cổng | Bằng chứng phải thu | Hiện có |
|---|---|---|
| Tích hợp | UHT/compiler nhận bốn tệp và module/macro đúng; binary đang chạy tương ứng source | NOT RUN |
| Setup và quyền gọi | Một nguồn tạo Pawn, đúng Controller sở hữu, Baseline/RouteReady đạt, mapping và focus đúng | NOT RUN |
| Ý định và chuyển động | M01–M09 với mốc input và snapshot sau update riêng; giữ geometry/collision khi bị chặn | NOT RUN |
| Yêu cầu và bắt đầu nhảy | J01/J02/J03 ghi bool/error, counter request và OnJumped; không lấy request true thay actual event | NOT RUN |
| Đất và thời điểm hạ cánh | J04–J07 có mode, cờ floor, Landed và mode-change theo thứ tự quan sát thực | NOT RUN |
| Nhánh từ chối và kết thúc | M10/G05–G08 là ca riêng; khóa/EndPlay dọn intent và đúng context, không giả toàn World đứng yên | NOT RUN |

Build lỗi thì dừng trước runtime, giữ lỗi đầu tiên và không dùng binary cũ để điền cổng mã mới. Wiring hết ngân sách mà chưa đủ context là SETUP_NOT_READY, chưa là kết luận thuật toán nhảy sai. Một harness gửi Axes=(2,0) chỉ chứng minh nhánh adapter của M10; nó không chứng minh mapping hoặc phần cứng tạo input đó.

Các ca hình học phải ghi cả kích thước/collision và hướng tiếp cận. Không nhận G01/G03 chỉ từ số 20 cm/20° trên một ô Details, không sửa floor hoặc teleport để ảnh cuối khớp. Nếu một bước lệch, lưu FAIL tại bước đầu và giữ phần chưa chạy là NOT RUN. Mọi cổng ở đây chưa có chứng cứ thực thi.

## 11. Tính toán trên giấy không thay cho engine

Với mô hình lý tưởng một chiều, bắt đầu đứng yên, gia tốc hằng 720 cm/s² tới trần 360 cm/s:

- Thời gian tới trần là 360/720 = **0.5 giây**.
- Quãng đường trước trần là 0.5 × 720 × 0.5² = **90 cm**.
- Nếu sau đó giữ đủ một giây tổng cộng, đoạn 0.5 giây còn lại ở 360 cho 180 cm; tổng lý tưởng là **270 cm**.

Với hãm hằng 900 cm/s² từ 360, mô hình tương tự cho thời gian 0.4 giây và quãng đường 72 cm.

Đây là **mô hình lý tưởng**, không phải oracle bit-exact. Khi so runtime cần thời điểm input, timestep, va chạm và settings; lệch 1 cm tự nó chưa chứng minh engine sai.

Hướng dẫn API `CalcVelocity` nêu đây là phần dùng trong cập nhật vận động và thông thường không cần caller ngoài tự gọi. Phép tính ở trên không là lý do thêm một lần CalcVelocity trong Controller. [CalcVelocity — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/CalcVelocity?application_version=5.5)

Analog 0.5 không buộc SubmitMove đặt Velocity=180; muốn kết luận đáp ứng analog cần ca ghi input, thời gian và vận tốc riêng.

## 12. Lựa chọn thiết kế và ngoại lệ

| Lựa chọn | Lý do | Đánh đổi |
|---|---|---|
| Một chủ vận động | Không có hai nơi tranh transform/velocity | Hành vi đặc biệt phải tích hợp đúng cơ chế |
| Hướng World cố định | Tách locomotion khỏi camera | Chưa là camera-relative controls |
| Request khác actual event | Không báo đã nhảy chỉ từ lời gọi API | Báo cáo phải giữ hai loại dữ kiện |
| Floor có cờ | Không trình bày cache ngoài thời hạn | UI cần ô “không có dữ liệu” |
| Khóa intent, không pause physics | Không chiếm mô phỏng | Nếu cần pause thật phải thiết kế khác |
| Defaults nền chặt | Giảm biến số | Tuning cảm giác là ca mới |

Axes lỗi bị từ chối trước thay LastAcceptedAxes. Khóa lệnh lại chủ động clear intent; không gộp hai nhánh thành “mọi false hoặc không có input đều giữ toàn bộ state”.

Mẫu không tự sửa capsule, ép Walking khi thiếu floor hoặc tạo Controller thay thế. Mode ngoài Walking/Falling bị từ chối cho command; EndPlay vẫn dọn intent nội bộ. Cấu hình không đạt thì dừng tích hợp, không retry mù.

### 12.1. Bàn giao một vòng sử dụng và nhánh ngoại lệ

Một vòng baseline nối các khả năng mà không trộn các oracle độc lập: từ phiên mới đã đứng trên sàn trống, đọc M01; giữ rồi thả W để quan sát intent có trước, vận tốc hãm sau; khi đã đứng lại, nhấn rồi thả Space như J01 và giữ riêng log request, OnJumped, Landed, mode-change. Cuối cùng khóa L trên đất rồi thử W như M08. Không yêu cầu một tọa độ cuối cố định cho thao tác tay chưa ghi thời lượng. Bộ source/graph, cấu hình và hồ sơ của vòng ấy mới là sản phẩm bàn giao; hiện chưa có binary hay lượt chạy được xác nhận.

Sáu lựa chọn ở bảng trên bảo vệ sáu ranh giới khác nhau: một chủ vận động tránh ghi đôi; hướng World cố định loại biến camera; request/actual tách ý định khỏi cập nhật; cờ floor giới hạn thời hạn cache; khóa intent không chiếm physics; defaults chặt giữ ca có thể đối chiếu. Chúng có đánh đổi thực: mẫu chưa có camera-relative movement, jump buffer hoặc tuning tùy ý. Thêm các khả năng đó cần đổi cả đặc tả, adapter và ca thử, không chỉ sửa một dòng hiển thị.

**Ngoại lệ trước nhận:** CheckCommandContext thất bại thì request chưa vào đúng fixture, không tăng JumpRequestsRejected. Khi đã qua context, bị khóa, còn giữ request hoặc đang Falling lại tăng counter từ chối theo nhánh cụ thể. Vì vậy một lần API trả false không tự nói counter nào phải đổi; giữ cả mã lỗi và snapshot. Giá trị axes sai bị chặn trước thay LastAcceptedAxes, trong khi SetCommandsEnabled(false) hợp lệ chủ động dọn intent. Không gộp các nhánh thành lời hứa “không thành công thì mọi state bất biến”.

**Ngoại lệ sau khi bỏ quyền:** UnPossessed khóa lệnh và dọn intent, nhưng fixture không có đường tự bật lại bAcceptingCommands cho một lần possess mới. Recipe hiện tại chỉ nghiệm thu Controller/Pawn nền; muốn chuyển quyền rồi tiếp tục phải có thao tác mở lại hợp lệ và ca riêng, không bỏ so sánh current Pawn để giữ cache cũ. Khi mode ra ngoài Walking/Falling, CheckCommandContext từ chối command; đường dọn nội bộ và EndPlay vẫn có trách nhiệm riêng.

RequestGalleryJump true chỉ ghi rằng Jump đã được gọi qua cổng. Nếu luồng engine hoặc điều kiện thay đổi trước update, dùng actual event và trạng thái thực để phân loại, không tự gọi OnJumped/Landed nhằm khớp counter. Tương tự, một LandingEvents mới có thể đến từ bước khỏi mép mà không có request nhảy nào. Các giới hạn trên được đọc từ code và API, chưa là báo cáo đã kích hoạt từng nhánh trong Unreal.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Sửa trong ca |
|---|---|---|
| Tốc độ phụ thuộc FPS | Nhân dt vào input rồi engine tích phân tiếp | Gửi hệ số không thứ nguyên |
| Đi chéo boost | Không kẹp vector hoặc hai tuyến gửi | Rà LastAxes và duy nhất một Triggered |
| Thả phím vẫn trôi | Nhầm intent với velocity | Đối chiếu braking, không gán zero để che |
| Input có nhưng bị tường chặn | Bỏ qua collision | Ghi capsule/tường, không teleport |
| Đỉnh nhảy báo grounded | Suy đất từ Velocity.Z gần zero | Dùng mode và cờ floor |
| Landed còn Falling bị coi là lỗi | Sai mốc callback | Tách log Landed và mode-change |
| Một lần giữ nhiều request | Jump nối Triggered hoặc driver kép | Started một lần, đủ release |
| L khóa mà vẫn rơi | Nhầm khóa input với pause | Giữ trọng lực theo hợp đồng |
| Không mở lại được sau khóa | Gỡ luôn mapping của L | Giữ Gate/Probe tới teardown |
| W/S không triệt tiêu | Sai accumulation | Cumulative và lưu asset |
| Mesh chân xuyên nền | Nhầm mesh với collider | Rà capsule và offset/collision |
| Defaults runtime khác C++ | Blueprint override hoặc binary cũ | Ghi class/config, build và mở phiên mới |
| UI sửa người cũ | Cache không so possession | GetControlledPawn, không Actor đầu tiên |
| Tính năng khác mất phím | ClearAllMappings/chia sẻ IMC mơ hồ | Gỡ đúng context, dùng router chung |
| Bảng PASS chỉ từ đọc mã | Expected bị dùng như observed | NOT RUN cho cổng chưa có chứng cứ |

## 14. Bài thực hành độc lập

### Bài 1. Đầu vào và đơn vị

Một mapping W+D cho Axes=(1,1). Tính vector LastAcceptedAxes mà SubmitMove giữ. Một bạn đề xuất gửi vector đó nhân 360 và nhân DeltaSeconds=0.02. Hãy nêu hai nhầm lẫn trong đề xuất.

### Bài 2. Mô hình tăng tốc

Dùng đúng mô hình lý tưởng mục 11, không có collision, gia tốc 720 và trần 360. Tính tốc độ và quãng đường tại 0.25 giây; sau đó tính quãng đường ở một giây. Nêu loại bằng chứng còn thiếu để biến kết quả ấy thành một nhận xét về runtime.

### Bài 3. Chọn dữ kiện về đất

Bạn ghi ba snapshot độc lập:

- A: Falling=true, Velocity.Z gần 0, bHasWalkableFloor=false.
- B: Ground=true, bHasWalkableFloor=true, normal gần (0,0,1).
- C: log trong Landed trước Super còn Falling, ngay sau đó có mode-change.

Ca nào cho phép trình bày walkable floor hiện hành? Ca nào tự nó chứng minh engine lỗi? Giải thích tại sao.

### Bài 4. Request không được nhận

Trong ca mới, người thử đi khỏi mép, nhấn Space khi Falling và giữ tới lúc đáp. Request trả GROUND_REQUIRED_NO_JUMP_BUFFER. Sau khi đáp, người thử than rằng phải tự nhảy vì Space còn giữ. Đó là bug của fixture hay yêu cầu mới? Nêu thao tác để thử một request mới đúng hợp đồng.

### Bài 5. Khóa và hãm

Character đang đi trên sàn với SpeedXY=360. Người thử nhấn L khóa và thấy sau một update vận tốc vẫn khác 0. Dùng cấu hình nền để nêu dự đoán lý tưởng về thời gian/quãng đường dừng; phân biệt điều đó với assertion được phép đặt ngay tại callback khóa.

### Bài 6. Rà một bản sửa

Đồng nghiệp đề nghị: “Trong mỗi Tick, nếu IsFalling và Velocity.Z gần 0 thì SetMovementMode Walking; nếu khóa thì SetActorLocation bằng vị trí frame trước; gọi CalcVelocity lần nữa để tăng tốc mượt”. Chỉ ra trách nhiệm bị vi phạm ở cả ba phần và đề xuất cách thu bằng chứng trước khi sửa.

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** Độ dài input là căn 2; mỗi thành phần sau kẹp khoảng 0.7071. Input là cường độ không thứ nguyên, không phải vận tốc 360 cm/s. Component đã mô phỏng theo thời gian nên nhân dt tại adapter làm input phụ thuộc frame. Không khắc phục bằng một hệ số lớn hơn tùy FPS.

**Bài 2.** Tại 0.25 giây, v=720×0.25=180 cm/s; s=0.5×720×0.25²=22.5 cm. Tại một giây, 90 cm tới trần cộng 180 cm sau trần bằng 270 cm. Muốn nhận xét runtime cần input/timestep và snapshot có thời điểm, settings, geometry và log của đúng bản build; mô hình trên giấy không cung cấp chúng.

**Bài 3.** B cho phép đọc floor theo cờ của snapshot. A vẫn là Falling ở gần đỉnh, không có sàn được xác nhận. C phù hợp với đặc điểm mốc Landed của engine. Không ca nào trong ba mô tả tự chứng minh bug. Muốn điều tra cần giữ thứ tự callback cùng setup, không chỉ tên một trường.

**Bài 4.** Đó là yêu cầu jump buffer mới, không là hành vi đã hứa. Fixture không gọi Jump khi request bị từ chối nên không có lệnh chờ đáp. Thả Space, chờ Ground/ContextValid, rồi nhấn mới để tạo Started và request mới. Đừng nối Completed vào Jump để làm giống buffer.

**Bài 5.** Mô hình hãm lý tưởng cho 360/900=0.4 giây, quãng đường 360²/(2×900)=72 cm. Ngay tại khóa chỉ xác nhận bAcceptingCommands=false, intent đã dọn và yêu cầu giữ nhảy đã bỏ. Không assert velocity=0 hay tọa độ không đổi ngay; dự đoán lý tưởng cần phép đo riêng khi so engine.

**Bài 6.** Phần đầu suy floor từ vận tốc dọc và cưỡng bức mode; phần thứ hai giành transform từ movement component; phần thứ ba chạy thêm một phần mô phỏng nội bộ. Thay bằng snapshot mode/floor theo cờ, log input/velocity và thời điểm, loại nguồn ghi cạnh tranh, dựng lại ca sàn phẳng trước. Nếu sau này cần pause hoặc custom mode, phải thiết kế hợp đồng riêng.

</details>

## 16. Câu hỏi tự kiểm tra

1. SubmitMove trả true có chứng minh Character đã đi được một centimet không?
2. Vì sao LastAcceptedAxes zero và SpeedXY khác zero có thể cùng đúng?
3. Vì sao snapshot ngay trong callback input có thể chưa có acceleration của input vừa gửi?
4. Một lần Landed có luôn phải tương ứng với một lần nhấn Jump không?
5. ReleaseGalleryJump có phải lệnh teleport về đất hoặc đặt Velocity.Z=0 không?
6. Khi bHasWalkableFloor=false, có được dùng FloorDistance=0 để báo chân đang chạm nền không?
7. Vì sao khóa lệnh vẫn giữ action Gate và Probe?
8. Vì sao một Character được cache hợp lệ vẫn phải được so với GetControlledPawn?
9. HasAuthority có đủ chứng minh fixture chỉ chạy Standalone không?
10. Một lần baseline đạt có chứng minh multiplayer, root motion và packaged đều đạt không?

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Nó xác nhận request qua cổng và input đã được gửi, không xác nhận dịch chuyển thực sau mô phỏng/collision.
2. Intent đã dọn nhưng velocity đang hãm hoặc chịu mô phỏng khác trong phạm vi; hai đại lượng có thời hạn khác nhau.
3. CharacterMovement xử lý ở bước update của nó; callback gửi input không tự ép phần update ấy chạy.
4. Không. Đi khỏi mép rồi rơi xuống nền cũng có thể tạo Landed mà không tăng ActualJumps.
5. Không. Nó kết thúc yêu cầu nhảy theo API, không hoàn tác quỹ đạo bằng phép gán tọa độ/vận tốc.
6. Không. Zero là giá trị mặc định không có ý nghĩa floor khi cờ false; UI cần placeholder.
7. Để người thực hành mở lại quyền nhận lệnh và quan sát trạng thái trong khi motion không nhận request mới.
8. Object còn tồn tại không có nghĩa nó còn là đại diện hiện hành của Controller; cache sai có thể sửa nhầm người.
9. Không. Code kiểm tra NetMode NM_Standalone một cách riêng; authority còn có ở các chế độ server khác.
10. Không. Mỗi yếu tố cần thiết kế, target và bằng chứng riêng; fixture hiện chỉ có phạm vi đã ghi.

</details>

## 17. Checklist nghiệm thu

- [ ] Bốn tệp đúng module, macro/generated include và binary tương ứng đã được đối chiếu.
- [ ] Đúng một nguồn tạo Character; Controller đọc đúng Pawn đang được nó possess.
- [ ] IA_Move đúng Axis2D/Cumulative và mapping dấu/trục đã lưu.
- [ ] Không nhân tốc độ hoặc dt vào cường độ AddMovementInput.
- [ ] Không có tuyến Tick thứ hai gửi lại axes hoặc ghi transform/velocity.
- [ ] Jump có Started và đủ Completed/Canceled; mã request tách khỏi actual event.
- [ ] Floor chỉ được trình bày khi cờ hợp lệ, không suy từ Velocity.Z.
- [ ] Log Landed và mode-change được giữ ở hai mốc, không ép chúng giống nhau.
- [ ] Khóa lệnh được thử riêng trên đất và trên không, không báo là pause physics.
- [ ] Ca tường, bậc, dốc có collision/geometry cụ thể, không chỉ ảnh render.
- [ ] Controller chỉ gỡ đúng IMC do fixture quản lý, có cleanup khi kết thúc.
- [ ] Mọi cổng chưa chạy vẫn NOT RUN; expected không được chép thành observed.
- [ ] Không suy multiplayer, root motion, platform khác hoặc hiệu năng từ ca Standalone này.

## 18. Tài liệu tham khảo chính thức

1. [Characters — Epic](https://dev.epicgames.com/documentation/unreal-engine/characters-in-unreal-engine?lang=en-US): thành phần và phạm vi lớp Character. Trang hiện hành không thay header của engine dự án.
2. [APawn::AddMovementInput — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APawn/AddMovementInput?application_version=5.5): hướng World, scale và cơ chế tích lũy input.
3. [UCharacterMovementComponent — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent?application_version=5.5): các thông số vận động và mode; đối chiếu khai báo thực tế khi tích hợp.
4. [ACharacter — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter?application_version=5.5): Jump, StopJumping và callback của Character.
5. [CanJumpInternal — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/CanJumpInternal?application_version=5.5): điều kiện nhảy mặc định, không thay validation nghiệp vụ của fixture.
6. [GetJumpMaxHoldTime — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/GetJumpMaxHoldTime?application_version=5.5): giới hạn giữ nhảy và lý do gọi StopJumping khi input chấm dứt.
7. [Landed — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/ACharacter/Landed?application_version=5.5): mốc callback còn Falling và vận tốc tại hạ cánh.
8. [MoveAlongFloor — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/MoveAlongFloor?application_version=5.5): floor trong quy trình di chuyển dọc sàn.
9. [GetCurrentAcceleration — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/GetCurrentAccele-?application_version=5.5): acceleration được cập nhật từ input; không tự gọi update để sửa ảnh chụp.
10. [CalcVelocity — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/UCharacterMovementComponent/CalcVelocity?application_version=5.5): ranh giới cập nhật vận động nội bộ.
11. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): action, context và cấu hình input của recipe Blueprint.
12. [InputActionAccumulationBehavior — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputActionAccumulationBehavior?application_version=5.6): khác biệt giữa Cumulative và lựa chọn độ lớn tuyệt đối cao nhất. Nguồn Python dùng để tra hợp đồng property, không có Python được chạy trong fixture.

API ghim 5.5 cần đối chiếu header khi dùng trên 5.6; trang Characters không ghim phiên bản hiện hiển thị UE 5.9 khi đối chiếu, không là bằng chứng fixture đã build trên 5.9. Nguồn không chứng nhận GalleryWalkLab đã compile/run. Fixture, oracle và bài tập là thiết kế học tập, chưa phải chứng cứ runtime.
