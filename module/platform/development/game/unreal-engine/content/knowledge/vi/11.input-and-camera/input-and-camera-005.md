# Thiết kế điều khiển bàn phím, chuột và tay cầm theo cùng một hành động

> **Trọng tâm bài học:** Người xem muốn dịch bản đồ và chọn một hiện vật, không muốn ứng dụng có ba bộ luật khác nhau cho phím E, nút chuột và nút tay cầm. **Nguyên tắc cốt lõi:** Thống nhất ý nghĩa và luật nhận kết quả, nhưng tách adapter theo đơn vị: tỷ lệ tốc độ cần giây, còn delta chuột không được nhân thời gian thêm lần nữa.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách ý định ứng dụng khỏi phím, nút và trục vật lý.
2. Dùng một action số cho ba thiết bị mà không nhân đôi luật.
3. Chuẩn hóa WASD/cần analog và phân biệt rate với delta chuột.
4. Thiết lập dead zone, độ nhạy, dấu trục và ownership theo LocalPlayer.
5. Phân biệt chứng cứ model, mapping, phần cứng và trải nghiệm.
6. Thiết kế ca từ chối và cleanup đúng owner mà không xóa input của feature khác.

## 1. Bối cảnh và phạm vi

Bài thuộc **Input và camera**, module Unreal Engine với Blueprint và C++. GalleryDeviceLab là bản đồ triển lãm ảo có ba hiện vật, không có chiến đấu, giao dịch hay thiết bị thực.

Mẫu nhắm project C++ **UE 5.6, Standalone, một LocalPlayer, game thread**. Chưa build/UHT/PIE hoặc thử hardware; mọi bảng là oracle. Trang API khác phiên bản được ghi rõ, không là chứng nhận biên dịch. Mẫu không triển khai CommonUI, đổi phím, mạng hoặc persistence; controller sở hữu context chuyên dụng, view chỉ đọc.

## 2. Cùng hành động không có nghĩa cùng tín hiệu

| Lớp | Ví dụ | Trách nhiệm |
| --- | --- | --- |
| Vật lý | E, chuột trái, face bottom | Thiết bị/mapping |
| Ý định | Select, PanRate, PanDelta | Action/modifier/trigger |
| Luật | Tìm hiện vật, chống trùng, giới hạn vị trí | Model |

Không viết ba nhánh chọn khác nhau cho ba nút. **IA_GallerySelect Boolean** nhận E/LMB/face bottom; một handler gọi cùng model, trả Closed, NoTarget, AlreadyMarked hoặc Added. Glyph thiết bị thuộc trình bày, không thuộc luật.

Epic mô tả action là ý định có kiểu, context là tập ánh xạ; bài dùng các khái niệm này để xây hợp đồng riêng. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

Với tín hiệu liên tục, cùng Vector2D chưa đủ:

- **PanRate:** WASD/cần trái là tỷ lệ tốc độ, nhân tốc độ và giây.
- **PanDelta:** Mouse XY là lượng dịch của lần xử lý, nhân độ nhạy, không nhân dt nữa.

Hai adapter cùng đi tới API dịch bản đồ. “Cùng hành động” nghĩa cùng ý nghĩa/kết quả, không bắt buộc cùng asset khi đơn vị khác. Hướng dẫn C++ Epic minh họa ánh xạ bàn phím và cần analog cho cùng ý định; hai adapter rate/delta dưới đây là lựa chọn thiết kế của GalleryDeviceLab, không phải mã đã được tài liệu chứng nhận chạy. [Ví dụ Input Actions C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coder-02-create-a-player-character-with-input-actions-in-cplusplus)

## 3. Sản phẩm mẫu: GalleryDeviceLab đa thiết bị

### 3.1. Dữ kiện

Đơn vị bản đồ không phải pixel, centimet World hoặc số đếm chuột thô.

- Vị trí ban đầu (0,0), mỗi trục giới hạn [−800;800].
- A(200,0), B(0,200), C(−200,0); bán kính chọn 70, không chồng nhau.
- Rate tối đa 400 đơn vị/giây game; chuột 2 đơn vị bản đồ/đơn vị input sau mapping.
- Giữ RMB thì drag có quyền, rate tạm không áp dụng; chuột không drag bị bỏ qua.
- Mỗi hiện vật thêm một lần vào tập; Reset về gốc/xóa tập, không đổi context.

### 3.2. Chính sách nhiều nguồn

WASD và stick cùng PanRate, **Cumulative** rồi clamp độ dài 1:

| Vector đã mapping | Tổng | Model dùng |
| --- | --- | --- |
| D(1,0) | (1,0) | (1,0) |
| D(1,0)+stick(0,1) | (1,1) | Khoảng (0,7071;0,7071) |
| D(1,0)+stick(−1,0) | (0,0) | (0,0) |
| D(1,0)+stick(1,0) | (2,0) | (1,0) |
| W(0,1)+S(0,−1) | (0,0) | (0,0) |

Đây là **cộng-giới hạn**, không phải thiết bị dùng sau thắng. Muốn ưu tiên nguồn phải giữ nguồn riêng; vector tổng không chứa thông tin ấy. Epic công bố accumulation và phạm vi modifier ở InputAction. [InputAction — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputAction?application_version=5.6)

### 3.3. Sản phẩm và luồng

Năm tệp native, năm action, một context, hai Blueprint, một map và view tùy chọn. Mã không tự tạo asset. Baseline thả nút giữa bước, không Select/Reset/Pan đồng thời; không hứa transaction các callback cùng frame.

```mermaid
flowchart TD
    K["WASD"] --> R["PanRate tổng hợp"]
    G["Cần qua dead zone"] --> R
    R --> N["Clamp hướng rồi nhân tốc độ và dt"]
    M["Mouse XY"] --> D["Delta nhân độ nhạy"]
    B["RMB"] --> P{"Drag"}
    P -->|Có| D
    P -->|Không| N
    N --> C["PanBy kiểm tra và clamp biên"]
    D --> C
    C --> S["Snapshot vị trí"]
    E["E hoặc LMB hoặc face bottom"] --> A["Select chung"]
    A --> L["Một luật tìm và chống trùng"]
    S --> L
    L --> O["Enum và code"]
    S --> V["View đọc"]
    O --> V
```

Sơ đồ mô tả quyền áp dụng, không thứ tự callback vật lý. Mouse có delta không tự tạo quyền drag.

## 4. Tạo action và mapping với đơn vị rõ ràng

### 4.1. Project

Project C++ thử nghiệm GalleryDeviceLab, bật Enhanced Input. Trong Input settings chọn EnhancedPlayerInput/EnhancedInputComponent mặc định. Rà giao diện engine thực tế. Thêm dependency còn thiếu vào Build.cs hiện có, không tạo module trùng:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[]
    {
        "Core", "CoreUObject", "Engine",
        "InputCore", "EnhancedInput"
    });
```

Macro export của mẫu là GALLERYDEVICELAB_API; đổi theo module thật nếu cần.

### 4.2. Năm action dưới /Game/Input/GalleryDevice/

| Asset | Value Type | Cấu hình action |
| --- | --- | --- |
| IA_GalleryPanRate | Axis2D | Cumulative; không trigger/modifier |
| IA_GalleryPanDelta | Axis2D | Không trigger/modifier |
| IA_GalleryDrag | Boolean | Không trigger/modifier |
| IA_GallerySelect | Boolean | Pressed threshold 0,5 |
| IA_GalleryReset | Boolean | Pressed threshold 0,5 |

Trigger When Paused tắt; không thêm trigger ở mapping của baseline. Pressed nhận cạnh vượt ngưỡng, không tiếp tục chỉ vì giữ. [InputTriggerPressed — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputTriggerPressed?application_version=5.6)

Nhấn E và nút gamepad chồng nhau không tự là hai lượt độc lập sau tổng hợp. Baseline thả hết giữa lần.

### 4.3. IMC_GalleryDevices, priority 0

| Action / key | Modifier mapping theo thứ tự |
| --- | --- |
| PanRate / D | Không |
| PanRate / A | Negate |
| PanRate / W | Swizzle YXZ |
| PanRate / S | Negate rồi Swizzle YXZ |
| PanRate / Gamepad Left Thumbstick 2D-Axis | Dead Zone Radial, Lower 0,20, Upper 1,00 |
| PanDelta / Mouse XY 2D-Axis | Không |
| Drag / Right Mouse Button | Không |
| Select / E | Không |
| Select / Left Mouse Button | Không |
| Select / Gamepad Face Button Bottom | Không |
| Reset / Home | Không |
| Reset / Gamepad Face Button Top | Không |

Không thêm cả Left2D và LeftX/Y. Không cài context template cạnh tranh trong baseline. Dead zone chỉ lọc mapping analog; Lower<Upper, miền còn lại được ánh xạ theo cấu hình. [InputModifierDeadZone — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputModifierDeadZone?application_version=5.6)

Mouse XY phải là delta, không absolute mouse position. Quy ước +X/+Y dịch model cùng dấu; view mới đổi Y sang Canvas. Rà dấu qua test trước khi chỉnh cảm giác, không negate ở cả mapping và code. Không thêm Scale By Delta Time cho chuột vì adapter delta không dùng dt. Giữ scalar 1 trong baseline.

## 5. Model native: một bộ luật không biết thiết bị

### 5.1. GalleryDeviceModel.h

Tệp này không có UCLASS hoặc generated header. Nó dùng kiểu toán học của Unreal nhưng không giữ UObject.

```cpp
#pragma once

#include "CoreMinimal.h"

enum class EGalleryPickResult : uint8
{
    Closed,
    NoTarget,
    AlreadyMarked,
    Added
};

struct FGalleryDeviceState
{
    FVector2D Position = FVector2D::ZeroVector;
    int32 MarkedCount = 0;
    FName LastAdded = NAME_None;
    bool bOpen = false;
};

class FGalleryDeviceModel
{
public:
    void OpenFresh()
    {
        Position = FVector2D::ZeroVector;
        Marked.Empty();
        LastAdded = NAME_None;
        bOpen = true;
    }

    void Close()
    {
        bOpen = false;
    }

    bool ResetOpen()
    {
        if (!bOpen)
        {
            return false;
        }

        Position = FVector2D::ZeroVector;
        Marked.Empty();
        LastAdded = NAME_None;
        return true;
    }

    bool StepRate(const FVector2D& Rate, double Seconds)
    {
        if (!bOpen
            || !IsFiniteVector(Rate)
            || !FMath::IsFinite(Seconds)
            || Seconds <= 0.0
            || Seconds > 0.1)
        {
            return false;
        }

        const FVector2D Bounded = Rate.GetClampedToMaxSize(1.0);
        return PanBy(Bounded * (400.0 * Seconds));
    }

    bool ApplyPointerDelta(const FVector2D& InputDelta)
    {
        if (!bOpen || !IsFiniteVector(InputDelta))
        {
            return false;
        }

        return PanBy(InputDelta * 2.0);
    }

    EGalleryPickResult Select(FName& OutCode)
    {
        OutCode = NAME_None;
        if (!bOpen)
        {
            return EGalleryPickResult::Closed;
        }

        const FName Found = FindAt(Position);
        if (Found.IsNone())
        {
            return EGalleryPickResult::NoTarget;
        }

        OutCode = Found;
        if (Marked.Contains(Found))
        {
            return EGalleryPickResult::AlreadyMarked;
        }

        Marked.Add(Found);
        LastAdded = Found;
        return EGalleryPickResult::Added;
    }

    FGalleryDeviceState Read() const
    {
        FGalleryDeviceState Result;
        Result.Position = Position;
        Result.MarkedCount = Marked.Num();
        Result.LastAdded = LastAdded;
        Result.bOpen = bOpen;
        return Result;
    }

private:
    static bool IsFiniteVector(const FVector2D& Value)
    {
        return FMath::IsFinite(Value.X)
            && FMath::IsFinite(Value.Y);
    }

    static FName FindAt(const FVector2D& Point)
    {
        constexpr double RadiusSquared = 70.0 * 70.0;

        if ((Point - FVector2D(200.0, 0.0)).SizeSquared()
            <= RadiusSquared)
        {
            return FName(TEXT("A"));
        }

        if ((Point - FVector2D(0.0, 200.0)).SizeSquared()
            <= RadiusSquared)
        {
            return FName(TEXT("B"));
        }

        if ((Point - FVector2D(-200.0, 0.0)).SizeSquared()
            <= RadiusSquared)
        {
            return FName(TEXT("C"));
        }

        return NAME_None;
    }

    bool PanBy(const FVector2D& MapDelta)
    {
        if (!bOpen || !IsFiniteVector(MapDelta))
        {
            return false;
        }

        const FVector2D Candidate = Position + MapDelta;
        if (!IsFiniteVector(Candidate))
        {
            return false;
        }

        Position.X = FMath::Clamp(Candidate.X, -800.0, 800.0);
        Position.Y = FMath::Clamp(Candidate.Y, -800.0, 800.0);
        return true;
    }

    FVector2D Position = FVector2D::ZeroVector;
    TSet<FName> Marked;
    FName LastAdded = NAME_None;
    bool bOpen = false;
};
```

### 5.2. Hợp đồng cần giữ

PanBy là đường commit chung: kiểm tra hữu hạn, clamp mỗi trục. Clamp không là lỗi; Position không bị làm tròn sang pixel.

StepRate nhận tỷ lệ và giây; ApplyPointerDelta nhận lượng input của một lần. Tên/getter Vector2D không tự bảo đảm đơn vị.

Select chỉ đổi tập/LastAdded khi Added. AlreadyMarked vẫn trả code, NoTarget xóa OutCode để caller không dùng code cũ. Close khóa ghi nhưng giữ snapshot cuối; OpenFresh mở phiên mới, ResetOpen chỉ hợp lệ khi đang mở.

Seconds ngoài (0;0,1] bị model từ chối. Controller cap dt còn 0,1, chủ động bỏ thời gian thừa khi hitch: giảm nhảy xa nhưng không bảo đảm theo kịp thời gian game. Muốn catch-up cần đặc tả/substep khác, không gọi mẫu là độc lập FPS tuyệt đối.

## 6. Controller: ghép tín hiệu vào một hợp đồng

### 6.1. GalleryDeviceController.h

Lớp giữ nguyên năm action và một context trong Class Defaults. Đây là ownership của fixture, không là service input dùng chung cho toàn project.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "GalleryDeviceModel.h"
#include "GalleryDeviceController.generated.h"

class UInputAction;
class UInputMappingContext;
class UEnhancedInputComponent;
class UEnhancedInputLocalPlayerSubsystem;
struct FInputActionValue;

UCLASS()
class GALLERYDEVICELAB_API AGalleryDeviceController
    : public APlayerController
{
    GENERATED_BODY()

public:
    AGalleryDeviceController();

    UFUNCTION(BlueprintCallable, Category = "GalleryDevice")
    bool ActivateLab();

    UFUNCTION(BlueprintCallable, Category = "GalleryDevice")
    void DeactivateLab();

    UFUNCTION(BlueprintPure, Category = "GalleryDevice")
    bool IsLabActive() const
    {
        return bReady;
    }

    UFUNCTION(BlueprintPure, Category = "GalleryDevice")
    FVector2D ReadMapPosition() const
    {
        return Model.Read().Position;
    }

    UFUNCTION(BlueprintPure, Category = "GalleryDevice")
    int32 ReadMarkedCount() const
    {
        return Model.Read().MarkedCount;
    }

    UFUNCTION(BlueprintPure, Category = "GalleryDevice")
    FName ReadLastAdded() const
    {
        return Model.Read().LastAdded;
    }

    UFUNCTION(BlueprintPure, Category = "GalleryDevice")
    FString DescribeLab() const;

    UFUNCTION(BlueprintCallable, Category = "GalleryDevice")
    FString RunModelChecks() const;

protected:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;

    virtual void PostProcessInput(
        const float DeltaTime,
        const bool bGamePaused) override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputMappingContext> DeviceContext;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputAction> PanRateAction;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputAction> PanDeltaAction;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputAction> DragAction;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputAction> SelectAction;

    UPROPERTY(EditDefaultsOnly, Category = "GalleryDevice|Input")
    TObjectPtr<UInputAction> ResetAction;

private:
    bool ValidateAssets() const;
    bool HasLocalLabContext() const;
    bool CanHandle() const;
    void RemoveOwnedBindings();
    void ClearTransientInput();

    void OnPanRate(const FInputActionValue& Value);
    void OnRateEnded(const FInputActionValue& Value);
    void OnPanDelta(const FInputActionValue& Value);
    void OnDragStarted(const FInputActionValue& Value);
    void OnDragEnded(const FInputActionValue& Value);
    void OnSelect(const FInputActionValue& Value);
    void OnReset(const FInputActionValue& Value);

    static const TCHAR* PickText(EGalleryPickResult Result);

    FGalleryDeviceModel Model;
    FVector2D PendingRate = FVector2D::ZeroVector;

    TWeakObjectPtr<UEnhancedInputComponent> BoundInput;
    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> InstalledSubsystem;
    TArray<uint32> OwnedBindingHandles;

    UPROPERTY(Transient)
    TObjectPtr<UInputMappingContext> InstalledContext;

    FString LastOperation = TEXT("NONE");
    bool bHasBegun = false;
    bool bBindingsReady = false;
    bool bOwnsContext = false;
    bool bReady = false;
    bool bDragging = false;
    bool bEnding = false;
};
```

InstalledContext lưu asset đã cài; hai weak pointer chỉ quan sát bên cung cấp.

### 6.2. GalleryDeviceController.cpp — setup và quyền sở hữu

```cpp
#include "GalleryDeviceController.h"

#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedInputSubsystemInterface.h"
#include "InputAction.h"
#include "InputActionValue.h"
#include "InputMappingContext.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryDevice, Log, All);

AGalleryDeviceController::AGalleryDeviceController()
{
    bShowMouseCursor = false;
    bEnableClickEvents = false;
    bEnableMouseOverEvents = false;
}

bool AGalleryDeviceController::ValidateAssets() const
{
    if (!IsValid(DeviceContext.Get()))
    {
        return false;
    }

    const UInputAction* Actions[] =
    {
        PanRateAction.Get(),
        PanDeltaAction.Get(),
        DragAction.Get(),
        SelectAction.Get(),
        ResetAction.Get()
    };

    TSet<const UInputAction*> Distinct;
    for (const UInputAction* Action : Actions)
    {
        if (!IsValid(Action) || Distinct.Contains(Action))
        {
            return false;
        }

        Distinct.Add(Action);
    }

    return PanRateAction->ValueType
            == EInputActionValueType::Axis2D
        && PanDeltaAction->ValueType
            == EInputActionValueType::Axis2D
        && DragAction->ValueType
            == EInputActionValueType::Boolean
        && SelectAction->ValueType
            == EInputActionValueType::Boolean
        && ResetAction->ValueType
            == EInputActionValueType::Boolean
        && PanRateAction->AccumulationBehavior
            == EInputActionAccumulationBehavior::Cumulative;
}

bool AGalleryDeviceController::HasLocalLabContext() const
{
    const UWorld* World = GetWorld();

    return IsInGameThread()
        && !bEnding
        && IsLocalController()
        && World != nullptr
        && World->IsGameWorld()
        && World->GetNetMode() == NM_Standalone
        && GetLocalPlayer() != nullptr;
}

bool AGalleryDeviceController::CanHandle() const
{
    return bReady
        && bBindingsReady
        && HasLocalLabContext();
}

void AGalleryDeviceController::BeginPlay()
{
    Super::BeginPlay();

    bHasBegun = true;
    FInputModeGameOnly Mode;
    SetInputMode(Mode);

    if (!ActivateLab())
    {
        UE_LOG(
            LogGalleryDevice,
            Warning,
            TEXT("Activation not ready: %s"),
            *DescribeLab());
    }
}

void AGalleryDeviceController::SetupInputComponent()
{
    DeactivateLab();
    RemoveOwnedBindings();

    Super::SetupInputComponent();

    UEnhancedInputComponent* Enhanced =
        Cast<UEnhancedInputComponent>(InputComponent);

    if (!Enhanced || !ValidateAssets())
    {
        LastOperation = TEXT("SETUP_REJECTED");
        UE_LOG(
            LogGalleryDevice,
            Warning,
            TEXT("Need EnhancedInputComponent and five valid assets"));
        return;
    }

    BoundInput = Enhanced;

    using FHandler = void (AGalleryDeviceController::*)(
        const FInputActionValue&);
    auto Bind = [&](const UInputAction* Action,
                    ETriggerEvent Event, FHandler Handler)
    {
        OwnedBindingHandles.Add(
            Enhanced->BindAction(Action, Event, this, Handler)
                .GetHandle());
    };

    Bind(PanRateAction.Get(), ETriggerEvent::Triggered,
        &AGalleryDeviceController::OnPanRate);
    Bind(PanRateAction.Get(), ETriggerEvent::Completed,
        &AGalleryDeviceController::OnRateEnded);
    Bind(PanRateAction.Get(), ETriggerEvent::Canceled,
        &AGalleryDeviceController::OnRateEnded);
    Bind(PanDeltaAction.Get(), ETriggerEvent::Triggered,
        &AGalleryDeviceController::OnPanDelta);
    Bind(DragAction.Get(), ETriggerEvent::Started,
        &AGalleryDeviceController::OnDragStarted);
    Bind(DragAction.Get(), ETriggerEvent::Completed,
        &AGalleryDeviceController::OnDragEnded);
    Bind(DragAction.Get(), ETriggerEvent::Canceled,
        &AGalleryDeviceController::OnDragEnded);
    Bind(SelectAction.Get(), ETriggerEvent::Triggered,
        &AGalleryDeviceController::OnSelect);
    Bind(ResetAction.Get(), ETriggerEvent::Triggered,
        &AGalleryDeviceController::OnReset);

    bBindingsReady = OwnedBindingHandles.Num() == 9;
    LastOperation = TEXT("BOUND");

    if (bHasBegun)
    {
        ActivateLab();
    }
}

bool AGalleryDeviceController::ActivateLab()
{
    if (bReady)
    {
        return CanHandle();
    }

    if (!HasLocalLabContext()
        || !bBindingsReady
        || !ValidateAssets())
    {
        LastOperation = TEXT("ACTIVATE_PRECONDITION");
        return false;
    }

    ULocalPlayer* Local = GetLocalPlayer();
    UEnhancedInputLocalPlayerSubsystem* Subsystem =
        Local->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>();

    if (!Subsystem)
    {
        LastOperation = TEXT("NO_LOCAL_INPUT_SUBSYSTEM");
        return false;
    }

    int32 ExistingPriority = INDEX_NONE;
    if (Subsystem->HasMappingContext(
        DeviceContext.Get(), ExistingPriority))
    {
        LastOperation = TEXT("CONTEXT_ALREADY_PRESENT");
        return false;
    }

    InstalledSubsystem = Subsystem;
    InstalledContext = DeviceContext;
    bOwnsContext = true;

    FModifyContextOptions Options;
    Options.bIgnoreAllPressedKeysUntilRelease = true;
    Options.bForceImmediately = false;

    Subsystem->AddMappingContext(
        InstalledContext.Get(), 0, Options);

    Model.OpenFresh();
    ClearTransientInput();
    bReady = true;
    LastOperation = TEXT("OPENED");
    return true;
}

void AGalleryDeviceController::ClearTransientInput()
{
    PendingRate = FVector2D::ZeroVector;
    bDragging = false;
}

void AGalleryDeviceController::DeactivateLab()
{
    bReady = false;
    ClearTransientInput();
    Model.Close();

    UEnhancedInputLocalPlayerSubsystem* Subsystem =
        InstalledSubsystem.Get();

    if (bOwnsContext
        && Subsystem
        && IsValid(InstalledContext.Get()))
    {
        FModifyContextOptions Options;
        Options.bIgnoreAllPressedKeysUntilRelease = true;
        Options.bForceImmediately = false;

        Subsystem->RemoveMappingContext(
            InstalledContext.Get(), Options);
    }

    bOwnsContext = false;
    InstalledContext = nullptr;
    InstalledSubsystem.Reset();
    LastOperation = TEXT("CLOSED");
}

void AGalleryDeviceController::RemoveOwnedBindings()
{
    bBindingsReady = false;

    if (UEnhancedInputComponent* Enhanced = BoundInput.Get())
    {
        for (const uint32 Handle : OwnedBindingHandles)
        {
            Enhanced->RemoveBindingByHandle(Handle);
        }
    }

    OwnedBindingHandles.Empty();
    BoundInput.Reset();
}

void AGalleryDeviceController::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEnding = true;
    DeactivateLab();
    RemoveOwnedBindings();

    Super::EndPlay(EndPlayReason);
}
```

**Tách bind khỏi activate:** có chín binding không có nghĩa context đã sẵn sàng. BeginPlay và SetupInputComponent đều có đường thử activate, còn API công khai cho phép driver thử lại sau khi đã sửa điều kiện. Không có vòng retry vô hạn hoặc Delay được dùng như bằng chứng readiness.

**Context phải chuyên dụng:** nếu asset đã hiện diện trước activate, mẫu từ chối thay vì chiếm nó rồi xóa khi đóng. Sau khi activate, không có feature khác được Add cùng asset ấy trong baseline. Cờ bOwnsContext không phải reference counting của nhiều chủ.

**Không dùng ClearAllMappings:** cleanup chỉ gửi Remove cho InstalledContext và chỉ gỡ chín handle đã lưu. API binding của Epic có phép gỡ theo handle. [RemoveBindingByHandle — Epic API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/RemoveBindingByHandle) Trang API không ghim engine của project; đối chiếu header EnhancedInputComponent.h khi tích hợp.

**Ready không là xác nhận rebuild:** bReady mô tả router chấp nhận công việc theo hợp đồng ứng dụng. AddMappingContext không trả chứng thư rằng mọi mapping đã hoạt động trong cùng lời gọi. Dữ liệu sẵn sàng và mapping đã rebuilt là hai mốc khác nhau. [EnhancedInputLocalPlayerSubsystem — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.6)

### 6.3. GalleryDeviceController.cpp — adapter và commit

Nối phần này vào cùng file .cpp, không tạo file thứ hai cùng tên lớp.

```cpp
void AGalleryDeviceController::OnPanRate(
    const FInputActionValue& Value)
{
    if (!CanHandle())
    {
        return;
    }

    if (Value.GetValueType() != EInputActionValueType::Axis2D)
    {
        PendingRate = FVector2D::ZeroVector;
        LastOperation = TEXT("RATE_TYPE_REJECTED");
        return;
    }

    const FVector2D Incoming = Value.Get<FVector2D>();
    if (!FMath::IsFinite(Incoming.X)
        || !FMath::IsFinite(Incoming.Y))
    {
        PendingRate = FVector2D::ZeroVector;
        LastOperation = TEXT("RATE_NONFINITE");
        return;
    }

    PendingRate = Incoming;
}

void AGalleryDeviceController::OnRateEnded(
    const FInputActionValue& Value)
{
    PendingRate = FVector2D::ZeroVector;
}

void AGalleryDeviceController::OnPanDelta(
    const FInputActionValue& Value)
{
    if (!CanHandle() || !bDragging)
    {
        return;
    }

    if (Value.GetValueType() != EInputActionValueType::Axis2D)
    {
        LastOperation = TEXT("DELTA_TYPE_REJECTED");
        return;
    }

    LastOperation = Model.ApplyPointerDelta(
        Value.Get<FVector2D>())
        ? TEXT("POINTER_APPLIED")
        : TEXT("POINTER_REJECTED");
}

void AGalleryDeviceController::OnDragStarted(
    const FInputActionValue& Value)
{
    if (!CanHandle())
    {
        return;
    }

    bDragging = true;
    PendingRate = FVector2D::ZeroVector;
    LastOperation = TEXT("DRAG_STARTED");
}

void AGalleryDeviceController::OnDragEnded(
    const FInputActionValue& Value)
{
    bDragging = false;
    PendingRate = FVector2D::ZeroVector;
}

const TCHAR* AGalleryDeviceController::PickText(
    EGalleryPickResult Result)
{
    switch (Result)
    {
    case EGalleryPickResult::Closed:
        return TEXT("CLOSED");
    case EGalleryPickResult::NoTarget:
        return TEXT("NO_TARGET");
    case EGalleryPickResult::AlreadyMarked:
        return TEXT("ALREADY_MARKED");
    case EGalleryPickResult::Added:
        return TEXT("ADDED");
    default:
        return TEXT("UNKNOWN");
    }
}

void AGalleryDeviceController::OnSelect(
    const FInputActionValue& Value)
{
    if (!CanHandle())
    {
        return;
    }

    if (Value.GetValueType() != EInputActionValueType::Boolean
        || !Value.Get<bool>())
    {
        LastOperation = TEXT("SELECT_VALUE_REJECTED");
        return;
    }

    FName Code;
    const EGalleryPickResult Result = Model.Select(Code);
    LastOperation = PickText(Result);

    UE_LOG(
        LogGalleryDevice,
        Log,
        TEXT("Select result=%s code=%s | %s"),
        PickText(Result),
        *Code.ToString(),
        *DescribeLab());
}

void AGalleryDeviceController::OnReset(
    const FInputActionValue& Value)
{
    if (!CanHandle())
    {
        return;
    }

    if (Value.GetValueType() != EInputActionValueType::Boolean
        || !Value.Get<bool>())
    {
        LastOperation = TEXT("RESET_VALUE_REJECTED");
        return;
    }

    ClearTransientInput();
    LastOperation = Model.ResetOpen()
        ? TEXT("RESET")
        : TEXT("RESET_REJECTED");
}

void AGalleryDeviceController::PostProcessInput(
    const float DeltaTime,
    const bool bGamePaused)
{
    Super::PostProcessInput(DeltaTime, bGamePaused);

    const FVector2D RateForThisFrame = PendingRate;
    PendingRate = FVector2D::ZeroVector;

    if (!CanHandle())
    {
        ClearTransientInput();
        return;
    }

    if (bGamePaused
        || !FMath::IsFinite(DeltaTime)
        || DeltaTime <= 0.0f)
    {
        ClearTransientInput();
        return;
    }

    if (!bDragging && !RateForThisFrame.IsNearlyZero())
    {
        const double UsedSeconds =
            FMath::Min(static_cast<double>(DeltaTime), 0.1);

        LastOperation = Model.StepRate(
            RateForThisFrame, UsedSeconds)
            ? TEXT("RATE_APPLIED")
            : TEXT("RATE_REJECTED");
    }
}

FString AGalleryDeviceController::DescribeLab() const
{
    const FGalleryDeviceState State = Model.Read();

    return FString::Printf(
        TEXT("Ready=%d Open=%d Drag=%d Position=(%.3f,%.3f) ")
        TEXT("Marked=%d LastAdded=%s Operation=%s"),
        bReady ? 1 : 0,
        State.bOpen ? 1 : 0,
        bDragging ? 1 : 0,
        State.Position.X,
        State.Position.Y,
        State.MarkedCount,
        *State.LastAdded.ToString(),
        *LastOperation);
}
```

PendingRate chỉ dùng một frame rồi xóa, không có callback mới thì không lặp rate cũ.

PostProcessInput là điểm sau xử lý input của PlayerController; đây không phải Tick của widget hoặc Actor level tùy ý. API PlayerController của Epic liệt kê điểm mở rộng này. [APlayerController — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5) Cần đối chiếu override của engine đang dùng; bài chưa kiểm chứng thứ tự thực tế bằng trace.

Vector tổng không cho biết nguồn thiết bị; glyph hoặc last-device-wins cần dữ liệu khác.

### 6.4. Harness model: không giả lập phần cứng

Nối hàm vào cùng .cpp. Nó tạo model riêng, không sửa phiên đang mở; gọi chủ động từ Blueprint debug rồi lưu chuỗi trả về. Có hàm không có nghĩa hàm đã chạy.

```cpp
FString AGalleryDeviceController::RunModelChecks() const
{
    int32 Failed = 0;
    TArray<FString> Lines;
    auto Check = [&](const TCHAR* Name, bool Match)
    {
        Failed += Match ? 0 : 1;
        Lines.Add(FString::Printf(
            TEXT("%s=%s"), Name,
            Match ? TEXT("MATCH") : TEXT("MISMATCH")));
    };
    auto Near = [](FVector2D A, FVector2D B)
    {
        return (A - B).Size() <= 0.001;
    };

    FGalleryDeviceModel Rate, Pointer, Other;
    Rate.OpenFresh();
    Pointer.OpenFresh();
    Other.OpenFresh();
    bool StepsAccepted = true;
    for (int32 I = 0; I < 5; ++I)
    {
        StepsAccepted =
            Rate.StepRate(FVector2D(1, 0), 0.1) && StepsAccepted;
    }
    Check(TEXT("rate"), StepsAccepted
        && Near(Rate.Read().Position, FVector2D(200, 0)));
    Check(TEXT("pointer"),
        Pointer.ApplyPointerDelta(FVector2D(100, 0))
        && Near(Pointer.Read().Position, Rate.Read().Position));
    FName Code;
    Check(TEXT("select"),
        Rate.Select(Code) == EGalleryPickResult::Added
        && Code == FName(TEXT("A")));
    Check(TEXT("duplicate"),
        Rate.Select(Code) == EGalleryPickResult::AlreadyMarked
        && Rate.Read().MarkedCount == 1);
    Code = FName(TEXT("OLD"));
    Check(TEXT("empty"),
        Other.Select(Code) == EGalleryPickResult::NoTarget
        && Code.IsNone());
    Other.StepRate(FVector2D(1, 1), 0.1);
    Check(TEXT("diagonal"),
        FMath::Abs(Other.Read().Position.Size() - 40.0) <= 0.001);
    Other.ResetOpen();
    Other.ApplyPointerDelta(FVector2D(1000, 0));
    Check(TEXT("clamp"),
        Near(Other.Read().Position, FVector2D(800, 0)));
    Check(TEXT("bad time"),
        !Other.StepRate(FVector2D(-1, 0), 0.2)
        && Near(Other.Read().Position, FVector2D(800, 0)));
    Other.Close();
    Code = FName(TEXT("OLD"));
    Check(TEXT("closed"),
        !Other.ApplyPointerDelta(FVector2D(-20, 0))
        && Other.Select(Code) == EGalleryPickResult::Closed
        && Code.IsNone());
    Lines.Add(FString::Printf(
        TEXT("MODEL_FAILURES=%d; NOT_A_DEVICE_TEST"), Failed));
    return FString::Join(Lines, TEXT("\n"));
}
```

Kết quả MATCH của model không phải kết quả UHT, mapping, focus hoặc tay cầm. Giữ lỗi từng check; không chỉ chép dòng tổng cuối.

## 7. GameMode tối thiểu và cách nối view

### 7.1. GalleryDeviceMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryDeviceMode.generated.h"

UCLASS()
class GALLERYDEVICELAB_API AGalleryDeviceMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryDeviceMode();
};
```

### 7.2. GalleryDeviceMode.cpp

```cpp
#include "GalleryDeviceMode.h"
#include "GalleryDeviceController.h"

AGalleryDeviceMode::AGalleryDeviceMode()
{
    PlayerControllerClass = AGalleryDeviceController::StaticClass();
    DefaultPawnClass = nullptr;
}
```

Không có Pawn vì con trỏ là dữ liệu 2D. Controller local/input stack vẫn phải được kiểm chứng trong engine thực tế.

### 7.3. Blueprint, map và view

Sau build thật:

1. Tạo BP_GalleryDeviceController kế thừa controller native, gán năm IA/một IMC.
2. Tạo BP_GalleryDeviceMode, chọn Blueprint controller trên làm PlayerController Class.
3. Map L_GalleryDevices override Blueprint mode; không thêm nguồn xử lý E/Home ở Level/Pawn.
4. Lưu/compile asset, mở Standalone một người, dilation 1, không pause.
5. Blueprint BeginPlay gọi Parent; native controller không gán asset sẽ bị từ chối, không nới validation để né.

View tùy chọn WBP_GalleryMap có vùng Canvas 800×800, marker A/B/C, con trỏ 12×12 và Text trạng thái. Không focusable, không bind input để sửa model. Controller tạo widget với Owning Player=Self; widget lấy Get Owning Player rồi cast, không lấy player 0 toàn cục.

Chọn anchor góc trên-trái, alignment (0,5;0,5) cho các marker/con trỏ. Dùng cùng phép đổi:

```text
CanvasPosition = (400 + MapPosition.X * 0.4,
                  400 - MapPosition.Y * 0.4)
```

CanvasSlot nhận CanvasPosition; marker A/B/C dùng chính tọa độ model đã cho. Không trộn công thức anchor giữa, không ghi số pixel làm tròn trở lại model. Rà DPI/padding riêng.

Tick widget chỉ đọc ReadMapPosition/ReadMarkedCount/ReadLastAdded/IsLabActive. Không Activate/Reset/Select từ Tick. Nếu thay Tick bằng timer, lưu handle và dọn trong Destruct.

Baseline GameOnly, ẩn con trỏ OS; LMB là tín hiệu input, không là UMG Button click. Menu có focus/cursor hiển thị cần hợp đồng capture khác, không coi là cùng ca thử.

## 8. Nghiệm thu: model, mapping, thiết bị và giới hạn

### 8.1. Model số cố định

Gọi RunModelChecks chủ động và lưu chuỗi trả về. Oracle:

| Ca | Model mới đã OpenFresh | Kỳ vọng |
| --- | --- | --- |
| M01 | Năm StepRate((1,0), 0.1) | (200,0) |
| M02 | ApplyPointerDelta((100,0)) | (200,0) |
| M03 | M01 rồi Select hai lần | Added A; AlreadyMarked A; count 1 |
| M04 | Select ở gốc với OutCode cũ | NoTarget; OutCode=None |
| M05 | StepRate((1,1), 0.1) | Dịch dài 40, mỗi trục khoảng 28,284 |
| M06 | Pointer delta(1000,0) | Clamp về (800,0) |
| M07 | Rate dt 0,2 | false, vị trí không đổi |
| M08 | Close rồi Pan/Select | Không ghi, Select=Closed |

M01/M02 chỉ chứng minh tương đương ở biên adapter. Chúng chưa chứng minh thiết bị thật tạo đúng tín hiệu. Đừng giữ D nửa giây bằng đồng hồ tay rồi đòi 200,000: cần log tổng dt/rate thực khi đo tích phân.

### 8.2. Input tích hợp

Các ca độc lập bắt đầu Reset, thả nút, mapping ổn định. Dùng debug action để đối chiếu mapping, không thay kết quả model:

| Ca | Thao tác | Kỳ vọng cần thu |
| --- | --- | --- |
| I01 | D rồi thả | X tăng, Y giữ; không trôi sau thả |
| I02 | W rồi thả | Y tăng theo model |
| I03 | W+D | Độ dài không nhanh hơn trục đơn |
| I04 | W+S | Rate tổng 0 theo Cumulative |
| I05 | Stick dưới lower threshold | Không dịch |
| I06 | Stick ra biên rồi về giữa | Không tiếp tục rate cũ |
| I07 | Di chuột không RMB | Model không đổi |
| I08 | Giữ RMB rồi di chuột | Delta được áp dụng, không nhân dt |
| I09 | Drag đã ổn định và giữ D | Không áp dụng rate |
| I10 | Ở gần A, lần lượt E/LMB/face bottom; thả giữa lần | Added rồi AlreadyMarked, cùng code A |
| I11 | Giữ E lâu tại A | Không thêm A liên tục |
| I12 | Reset bằng Home/face top ở ca riêng | Gốc/count 0/LastAdded=None |

I09 không chứng minh thứ tự callback ở frame bắt đầu drag. I10 phải ghi vị trí/code, không chỉ count. Tập chống trùng có thể che input phát lặp: khi kiểm tra số callback, thêm trace quan sát ở handler và ghi rõ thay đổi.

### 8.3. Phần cứng và vòng đời

Thử riêng bàn phím, chuột với GameOnly/capture ổn định, tay cầm cụ thể đã kết nối. Ghi model/driver/platform, owner/controller và map. Một lượt Windows không chứng minh mọi tay cầm hay splitscreen.

Ca cấu hình sai:

- R01 thiếu asset/sai kiểu/trùng action: setup từ chối.
- R02 PanRate không Cumulative: setup từ chối, không đổi oracle.
- R03 context đã có chủ khác: activate từ chối, không chiếm/xóa.
- R04 Deactivate đang input và gọi lặp: khóa ghi, dọn transient, không xóa context khác.
- R05 Activate lại: phiên mới gốc/count 0; nút đang giữ theo rebuild policy tới khi thả.
- R06 setup lại có kiểm soát: gỡ handle cũ trước bind mới.
- R07 EndPlay/phiên mới: không sử dụng controller/widget lượt cũ.

Native validation không duyệt hết key/modifier/trigger trong IMC; Activate true chưa chứng minh recipe asset đúng.

**Ca chưa được tự xử lý đầy đủ:** rút/nối tay cầm, mất focus khi đang drag, nhiều LocalPlayer. Mẫu không đăng ký hotplug/application-deactivate callback. PendingRate dùng một frame không chứng minh Drag luôn được giải phóng. Nếu sau mất focus trạng thái không rõ, DeactivateLab kết thúc fixture; đó là thao tác chủ động, không phải bằng chứng hỗ trợ tự động. Sản phẩm phải bổ sung lifecycle nền tảng/router trước khi công bố các ca này đạt.

### 8.4. Phiếu chứng cứ chưa chạy

```json
{
  "fixture": "GalleryDeviceLab",
  "targetEngine": "5.6",
  "observedPatchBuild": null,
  "netMode": "Standalone",
  "localPlayers": 1,
  "nativeBuild": "NOT RUN",
  "modelHarness": "NOT RUN",
  "mappingCases": "NOT RUN",
  "hardwareCases": "NOT RUN",
  "deviceAndDriver": null,
  "observedSnapshots": null
}
```

Ghi target/configuration, asset path, launch mode và log đúng lượt. Build lỗi thì dừng runtime ở NOT RUN. Model đúng không điền thay hardware; action Triggered không chứng minh đã chọn đúng vật. Không chép oracle sang observed.

### 8.5. Cổng chứng cứ không thay thế nhau

Hồ sơ của một lượt phải gắn đúng năm tệp, năm IA, IMC, Controller class, map, engine patch/build, target/configuration và thiết bị đang thử. Ghi cả giá trị trước/sau lẫn bool/enum của thao tác; tên A hoặc con số count một mình không phân biệt được chọn đúng hiện vật với một handler không chạy.

| Cổng | Bằng chứng cần giữ của đúng lượt | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler của đủ năm tệp, dependency và macro thực tế; binary tương ứng source đang đánh giá | NOT RUN |
| Model và đơn vị | Từng check M01–M08, input đã truyền và snapshot; phép rate/pointer được nhận diện là harness riêng | NOT RUN |
| Mapping và tổng hợp | Asset thật, kiểu/accumulation/modifier, action debug của I01–I06; W+S và tổng chéo được ghi riêng | NOT RUN |
| Chọn qua ba thiết bị | I10 có vị trí/code/enum, thứ tự nhấn và thả; trace callback riêng nếu muốn kiểm tra số lần handler | NOT RUN |
| Drag và lifecycle | I07–I09 cùng R04–R07; cổng Ready, cache rate/drag và state đóng/mở, không dùng controller cũ | NOT RUN |
| Hardware và phạm vi | Mẫu tay cầm/driver/platform, focus/capture thực; hotplug, mất focus và splitscreen vẫn chưa được hỗ trợ đầy đủ | NOT RUN |

Build chưa đạt thì lưu lỗi đầu tiên và dừng các cổng runtime; không dùng kết quả của binary cũ để nhận source mới. MODEL_FAILURES=0 chỉ nhận các phép có trong harness, không thay cho mapping hay thiết bị. Khi một ca input lệch, lưu action value và snapshot đầu tiên lệch trước khi sửa; không tăng dead zone, đổi oracle hay reset model chỉ để ảnh cuối giống bảng. Nếu chưa tạo được điều kiện mất focus khi đang drag, báo chưa có chứng cứ cho ranh giới đó, không suy từ một lần Deactivate chủ động rằng ứng dụng đã tự xử lý focus.

## 9. Vì sao chọn thiết kế này?

1. **Một model:** đổi thiết bị không đổi bán kính/chống trùng; đổi glyph cần dữ liệu nguồn riêng.
2. **Hai đường rate/delta:** nhiều asset hơn nhưng đơn vị đúng; cùng API PanBy sau adapter.
3. **Cộng rồi giới hạn:** tránh tăng tốc nhờ nhiều nguồn, đổi lại nguồn ngược triệt tiêu; không là last-device-wins.
4. **Drag chặn rate:** quyền ứng dụng rõ, đổi lại cần đường kết thúc/mất focus riêng.
5. **View snapshot:** UI không có luật riêng, nhưng phải refresh/readiness đúng owner.
6. **Cleanup theo ownership:** không ảnh hưởng context ngoài; chưa giải quyết nhiều chủ cùng asset.

Ngoại lệ: context có sẵn thì từ chối, không ClearAllMappings; thiếu LocalPlayer không lấy player 0 khác; mouse không tới handler thì rà capture/mapping trước model.

Baseline không có listener ngoài tái nhập Activate/Deactivate trong thông báo Add/Remove. Muốn cho phép điều ấy phải bổ sung guard/state machine cài đặt; mẫu không hứa transaction xuyên subsystem.

Không đồng nhất khoảng cách tay di chuột với góc cần. Một bên là delta, bên kia là rate giữ theo thời gian; nghiệm thu cùng luật, không đồng nhất đại lượng vật lý.

### 9.1. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm hoàn chỉnh gồm năm tệp native ở mục 5–7, dependency hiện có, năm action và một context đúng mục 4, hai Blueprint/map cùng view tùy chọn ở mục 7.3. Một vòng sử dụng là mở lab ở gốc, tới vùng A bằng một nguồn pan đã ghi, chọn bằng E, thả rồi chọn lại bằng LMB và face bottom khi vị trí vẫn ở A; cuối cùng Reset rồi Select ở gốc. Đầu ra kỳ vọng trước Reset là Added A, AlreadyMarked A, AlreadyMarked A và MarkedCount=1; sau Reset là NoTarget với OutCode=None. Cần thu vị trí thực ở mốc chọn; việc đã bật action không đủ để kết luận con trỏ ở trong bán kính 70.

Sáu lựa chọn trên gắn với sáu trách nhiệm khác nhau. Một model giữ cùng luật tìm/chống trùng, nhưng không tự sửa một mapping sai. Hai adapter giữ đúng đơn vị, nhưng không làm mọi thiết bị có cùng độ nhạy vật lý. Cộng-giới hạn giữ trần tốc độ, đổi lại có thể triệt tiêu hai nguồn ngược và không giữ lịch sử thiết bị cuối. Drag cấp quyền riêng cho chuột, đổi lại cần chính sách focus ngoài baseline. Snapshot tránh UI ghi đôi, còn cleanup theo owner tránh dọn nhầm feature; cả hai vẫn cần lifecycle đã đặc tả khi mở lại.

**Từ chối trước mở:** ValidateAssets kiểm tra đủ năm action khác nhau, kiểu giá trị và Cumulative của PanRate; nó không duyệt hết mapping. Activate từ chối context đã có trước khi cài, không gọi ClearAllMappings để giành quyền. Thiếu LocalPlayer hoặc EnhancedInputComponent thì dừng setup và giữ cổng tích hợp/input là chưa thử; không tạo subsystem tạm hoặc chọn một player khác để che lỗi.

**Từ chối trong phiên:** Rate sai kiểu hoặc không hữu hạn xóa PendingRate trước khi tiếp tục; nó không reset tập đánh dấu. Delta không được áp dụng khi chưa drag; Closed/NoTarget/AlreadyMarked lại là ba kết quả khác nhau của Select, không cùng một kiểu lỗi để retry. Khi mở lại sau Deactivate, OpenFresh tạo state mới chứ không rollback phiên trước. Các đường này là hợp đồng đọc từ mã, chưa có bằng chứng chúng đã chạy trong Unreal.

Add/Remove có thể phát thông báo cho bên khác, nhưng fixture không cho listener tái nhập Activate/Deactivate trong các thông báo ấy. Nếu sản phẩm cần điều đó, phải thêm state/guard cho quá trình cài đặt rồi định nghĩa kết quả sau side effect; cờ bOwnsContext hiện có không là transaction hoặc lease dùng chung. Khi mất focus hay hotplug ngoài phạm vi, dừng fixture có chủ đích và giữ log thay vì công bố hỗ trợ tự phục hồi.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Cùng delta chuột nhưng dịch phụ thuộc FPS | Nhân dt lần nữa làm lượng dịch đã lấy mẫu bị tích phân sai đơn vị | Đưa delta qua ApplyPointerDelta, chỉ nhân độ nhạy; giữ M02 tách khỏi rate |
| Stick cho khoảng đi thay đổi theo số frame | Coi tỷ lệ giữ cần là delta mỗi frame nên không có đơn vị giây | Ghi rate và dùng StepRate với UsedSeconds ở đúng một nơi |
| Đi chéo hoặc hai nguồn cùng chiều nhanh hơn trần | Chưa giới hạn độ dài vector tổng, clamp từng trục không chặn độ dài chéo | Giữ GetClampedToMaxSize(1.0); đối chiếu ca tổng hai nguồn và M05 |
| W+S vẫn đi một phía | Accumulation/default asset không đúng chính sách cộng, một mapping có thể lấn nguồn khác | Chọn Cumulative cho PanRate, rà key/modifier thật và action value của I04 |
| Stick tự trôi khi ở giữa | Nhiễu tâm hoặc đồng thời map Left2D và X/Y tạo nguồn lặp | Giữ một mapping 2D, dead zone tại nguồn analog và ghi thiết bị/threshold đã dùng |
| Một lần chọn có hai đường cập nhật | Widget/Level/Pawn cũng chạy luật chọn nên thứ tự và count lệch | Giữ OnSelect là đầu vào luật duy nhất; widget chỉ đọc snapshot |
| Count=1 bị dùng để chứng minh callback chỉ một lần | Tập Marked che các lần gọi trả AlreadyMarked | Thu trace tại handler riêng với kết quả enum/code; không lấy count thay callback count |
| Di chuột làm con trỏ nhảy tới một vùng khác | Absolute position bị đưa vào adapter nhận lượng dịch | Rà Mouse XY và đơn vị; không truyền tọa độ Canvas hay màn hình vào ApplyPointerDelta |
| Feature khác mất phím sau đóng lab | ClearAllMappings dọn cả context ngoài quyền của fixture | Chỉ Remove InstalledContext và các binding handle đã lưu; chia sẻ asset cần router riêng |
| Sau mở lại còn drag hoặc rate cũ | Cache cũ/lifecycle focus chưa được dọn, trạng thái mở bị nhầm với trạng thái thiết bị | Thu quyền bReady trước, ClearTransientInput; thử focus riêng và không công bố hotplug đã hỗ trợ |
| View của một người đọc state của người khác | Getter player 0 toàn cục bỏ qua owner của widget/controller | Dùng Get Owning Player và LocalPlayer của chính Controller được kiểm tra |
| Marker không trùng con trỏ dù model chọn đúng | Hai phép đổi anchor/dấu Y/DPI khác nhau tạo sai lệch trình bày | Dùng cùng model→Canvas cho marker/con trỏ; không ghi pixel làm tròn ngược về model |
| Báo đa nền tảng đạt sau một tay cầm trên Windows | Phạm vi một lượt bị suy rộng sang driver/focus/cấu hình chưa thử | Ghi đúng hardware/platform và giữ các cổng chưa thử là NOT RUN |

## 11. Bài thực hành độc lập

Các bài sau không cần giả định một runtime đã thành công. Tự giải trước khi mở đáp án.

### Bài 1. Cùng ý định hay cùng asset?

Một nhóm đề xuất ghép chuột XY và cần trái vào IA_Move duy nhất rồi gọi Position += Value×400×dt cho cả hai. Nhóm nói vì chỉ có một asset nên đã thống nhất đa thiết bị.

Hãy chỉ ra đơn vị bị trộn, đề xuất ranh giới action/adapter và nêu một hành động số có thể dùng chung một asset cho cả ba loại thiết bị.

### Bài 2. Tính dịch chuyển theo rate

Model mới. Gửi StepRate((1,1), 0.1) ba lần, không có input khác.

1. Tính độ dài dịch sau ba bước.
2. Tính xấp xỉ từng thành phần vị trí.
3. So với ba bước StepRate((1,0), 0.1), quãng đường khác nhau không?
4. Nếu controller nhận một frame dt=0,25 thì bài dùng bao nhiêu giây trong frame đó?

### Bài 3. Chuột và chọn chống trùng

Model mới. Gửi ApplyPointerDelta((100,0)), rồi gọi Select từ ba lần nhấn độc lập E, LMB và nút mặt dưới gamepad; không dịch giữa các lần.

Nêu vị trí, ba kết quả enum/code, MarkedCount và LastAdded cuối. Sau ResetOpen rồi Select ngay, kết quả nào được trả, và OutCode có được giữ A không?

### Bài 4. Cộng hai nguồn

Xem các vector đã qua mapping, không tự tính thêm dead zone:

- Ca A: keyboard=(1,0), stick=(1,0).
- Ca B: keyboard=(1,0), stick=(−1,0).
- Ca C: keyboard=(0,1), stick=(1,0).

Mỗi ca là model mới, dt=0,1. Tính vector tổng, vector sau giới hạn và vị trí. Chính sách này có chứng minh thiết bị dùng sau thắng không?

### Bài 5. Rà cleanup

Một feature khác đã dùng IMC_GalleryDevices. Người sửa muốn bỏ kiểm tra context có sẵn và khi EndPlay gọi ClearAllMappings. Họ cho rằng cờ bOwnsContext=true đủ để chứng minh chỉ context của họ bị ảnh hưởng.

Nêu hai sai lầm về ownership và một thiết kế phù hợp nếu nhiều feature thật sự cần dùng chung context.

### Bài 6. Phân loại bằng chứng

Bạn có bốn quan sát:

1. RunModelChecks trả MODEL_FAILURES=0.
2. Debug hiển thị đúng IMC và PanRate thay đổi khi nhấn D.
3. Một tay cầm cụ thể chơi được I10 trong Windows Standalone.
4. Count không tăng sau lần nhấn E đầu tiên tại A.

Mỗi quan sát cho phép kết luận gì và chưa cho phép kết luận gì? Đặc biệt, quan sát 4 có chứng minh handler chỉ được gọi một lần không?

## 12. Câu hỏi tự kiểm tra

1. Vì sao tên action không nên là “XboxA” nếu ý nghĩa là Select?
2. Một action Axis2D có tự nói đơn vị là vận tốc hay độ dịch không?
3. Vì sao PanDelta không nhân dt trong fixture?
4. Đặt dead zone ở mapping stick khác đặt trên action chung ở điểm nào?
5. Cumulative cộng hai vector có tự giới hạn tốc độ tối đa không?
6. Drag đang ổn định thì rate được xử lý thế nào, và lúc đóng lab phải dọn gì?
7. ActivateLab=true có chứng minh mọi key đã được rebuild và phần cứng hoạt động không?
8. Vì sao NoTarget phải ghi OutCode=None dù caller có thể đã lưu A?
9. Bộ count chống trùng khác bộ đếm raw callback thế nào?
10. Một test LocalPlayer có đủ để công bố splitscreen và mọi nền tảng không?

## 13. Đáp án và hướng tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** Cần giữ rate là tỷ lệ không thứ nguyên và nhân tốc độ×giây; chuột cung cấp lượng dịch mỗi lần xử lý nên chỉ nhân độ nhạy. Hai giá trị cùng là Vector2D không khiến chúng cùng đơn vị. Giữ PanRate/PanDelta riêng hoặc viết modifier chuyển đơn vị có hợp đồng rõ; sau adapter cùng gọi API dịch bản đồ. Select có thể dùng một asset Boolean với E/LMB/face bottom vì cùng yêu cầu xác nhận theo vị trí hiện tại. Không viết ba thuật toán tìm hiện vật.

**Bài 2.** Vector (1,1) được giới hạn thành khoảng (0,7071068;0,7071068). Mỗi bước dài 400×0,1=40; ba bước cùng hướng dài 120. Mỗi trục khoảng 84,8528. Ba bước trục đơn cũng dài 120, nhưng vị trí (120,0). Controller dùng 0,1 của frame 0,25; phần 0,15 không được tích phân. Đây là cap có đánh đổi, không phải bảo đảm theo kịp thời gian thực.

**Bài 3.** Delta (100,0)×2 cho vị trí (200,0), trùng tâm A. Ba lần chọn trả Added A, AlreadyMarked A, AlreadyMarked A; count 1 và LastAdded=A. ResetOpen đưa về gốc/count 0/LastAdded=None. Select ở gốc trả NoTarget, OutCode=None; không được dùng A cũ làm mục tiêu của lần hiện tại. Kết quả dùng chung luật, không phụ thuộc nút đã kích hoạt.

**Bài 4.** Ca A tổng (2,0), giới hạn (1,0), vị trí (40,0). Ca B tổng (0,0), giới hạn vẫn 0, vị trí gốc. Ca C tổng (1,1), giới hạn khoảng (0,7071;0,7071), vị trí khoảng (28,2843;28,2843). Không ca nào lưu thứ tự thiết bị. Muốn last-device-wins cần dữ liệu nguồn/thời điểm và arbitration riêng, không thể suy từ tổng.

**Bài 5.** Một cờ local không tạo quyền sở hữu độc quyền trên asset mà người khác cũng cài. ClearAllMappings xóa cả context không thuộc feature. Cần router/lease manager chung quản lý nhu cầu của nhiều feature và quyết định Add/Remove thật, hoặc mỗi feature có asset context riêng cùng hợp đồng va chạm rõ. Không dùng bOwnsContext để che thiếu giao thức chia sẻ. Mẫu hiện tại chọn context chuyên dụng và từ chối nếu đã có.

**Bài 6.** (1) Chỉ cho biết các kỳ vọng của harness model khớp trong lượt đã chạy; chưa chứng minh UHT của mọi file mới, mapping hay hardware. (2) Cho bằng chứng lớp input với context/action đó; chưa chứng minh luật chọn và thiết bị khác. (3) Cho bằng chứng phần cứng/cấu hình đã ghi; chưa chứng minh hotplug, splitscreen hoặc platform khác. (4) Chỉ xác nhận tập đánh dấu không nhận thêm A trong các lần quan sát. Handler có thể vẫn chạy rồi nhận AlreadyMarked; cần trace handler và trigger configuration để đánh giá số callback.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Tên theo thiết bị ràng buộc ngôn ngữ gameplay với một phần cứng. Select mô tả ý định ổn định; glyph và tên nút được giải quyết ở lớp mapping/trình bày.
2. Không. Value Type chỉ mô tả hình dạng số. Đơn vị và ý nghĩa do hợp đồng adapter/model quy định.
3. Nó đã là lượng dịch của một lần xử lý. Nhân dt lần nữa thay ý nghĩa và có thể làm cảm giác phụ thuộc tần suất mẫu/frame.
4. Modifier trên mapping chỉ xử lý nguồn đó trước tổng hợp; modifier action tác động giá trị action sau các mapping theo cấu hình. Chọn sai phạm vi có thể làm keyboard chịu bộ lọc analog không mong muốn.
5. Không. Chính model clamp magnitude về 1. Không dùng tổng Cumulative trực tiếp như tốc độ không giới hạn.
6. Không áp dụng rate khi bDragging. Khi đóng phải chặn bReady, xóa PendingRate/drag, đóng model và gỡ đúng context/binding ở ranh giới phù hợp.
7. Không. Đó là trạng thái router theo source; rebuild và hành vi thiết bị cần chứng cứ riêng. Add gọi xong không thay cổng runtime.
8. Output phải thuộc lần gọi hiện tại. Để sót A có thể làm caller hiển thị hoặc xử lý lại một mục tiêu không được lần này xác nhận.
9. Tập đếm kết quả nghiệp vụ duy nhất; callback đếm số lần input handler được gọi. Một tập ổn định có thể che input bị lặp.
10. Không. Mỗi cấu hình có context, owner, focus và phần cứng riêng cần thử. Báo đúng phạm vi đã có bằng chứng.

</details>

## 14. Checklist nghiệm thu và áp dụng

- [ ] Phân biệt được phím vật lý, Input Action và luật chọn của model.
- [ ] Gán đúng năm asset khác nhau và đúng Value Type.
- [ ] Chọn Cumulative cho PanRate có chủ đích; đối chiếu W+S và input hỗn hợp.
- [ ] Chỉ lọc dead zone ở mapping analog của baseline.
- [ ] Chỉ có một handler Select cho E, LMB và nút mặt dưới gamepad.
- [ ] Kiểm tra đơn vị rate/delta và xác nhận không nhân dt hai lần cho chuột.
- [ ] Rà normalize độ dài tổng, biên vị trí và chính sách cap dt.
- [ ] Dùng đúng controller/LocalPlayer của view, không chọn nhầm owner.
- [ ] Giữ context chuyên dụng; gỡ asset/handle của mình, không xóa toàn cục.
- [ ] Phân biệt model harness, mapping debug, thiết bị thật và cảm giác người dùng.
- [ ] Ghi rõ ca mất focus/hotplug chưa được triển khai hoặc chưa đạt.
- [ ] Đối chiếu dấu Y/anchor bằng cùng biến đổi cho con trỏ và marker.
- [ ] Ghi engine patch/build, hardware/driver và NOT RUN cho cổng chưa thử.
- [ ] Không công bố mọi thiết bị/nền tảng chỉ từ một lượt Standalone.

**Điểm mang theo:** thiết kế đa thiết bị bắt đầu từ cùng một ý nghĩa, cùng bộ luật và cùng tiêu chí đạt. Nó không bắt đầu bằng việc giấu mọi tín hiệu vào một Vector2D rồi hy vọng cùng công thức sẽ đúng.

## 15. Tài liệu tham khảo chính thức

Nguồn giải thích engine; model, tọa độ, giới hạn, bài tập và oracle GalleryDeviceLab là thiết kế riêng, chưa là kết quả runtime.

1. [Enhanced Input — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): action/context/modifier/trigger.
2. [InputAction — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputAction?application_version=5.6): accumulation và phạm vi modifier.
3. [InputModifierDeadZone — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputModifierDeadZone?application_version=5.6): ngưỡng và kiểu lọc.
4. [InputTriggerPressed — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/InputTriggerPressed?application_version=5.6): cạnh vượt ngưỡng.
5. [EnhancedInputLocalPlayerSubsystem — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.6): ownership/rebuild.
6. [FModifyContextOptions — API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions?application_version=5.5): phím đang giữ.
7. [RemoveBindingByHandle](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/RemoveBindingByHandle): cleanup.
8. [APlayerController — API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/APlayerController?application_version=5.5): điểm xử lý input.
9. [Ví dụ Input Actions C++](https://dev.epicgames.com/documentation/en-us/unreal-engine/coder-02-create-a-player-character-with-input-actions-in-cplusplus): đường thiết bị khác nhau.

Các trang Python chỉ là tham chiếu property, không có Python chạy trong mẫu. RemoveBindingByHandle và hướng dẫn C++ không ghim phiên bản đang hiển thị UE 5.9 khi đối chiếu; dùng để tra hợp đồng, không coi là bằng chứng fixture nhắm 5.6 đã build. FModifyContextOptions và APlayerController được ghim 5.5, nên vẫn phải đối chiếu header engine của project khi tích hợp. Mọi cổng runtime hiện là **NOT RUN**.
