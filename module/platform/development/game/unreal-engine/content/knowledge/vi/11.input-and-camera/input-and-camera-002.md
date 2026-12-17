# Đọc giá trị đầu vào và phân biệt các giai đoạn của Input Action

> **Trọng tâm bài học:** Giá trị của một Input Action và sự kiện của action trả lời hai câu hỏi khác nhau: action công bố dữ liệu gì, và bộ đánh giá trigger vừa đi qua giai đoạn nào. **Nguyên tắc cốt lõi:** Đọc đúng kiểu và đúng giai đoạn rồi mới xét quyền tác động; một lần giữ nút chỉ được xác nhận một lần dù callback Triggered có thể lặp, còn thả sớm phải kết thúc phần chờ mà không tạo kết quả thành công.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn cách đọc Boolean, Axis1D, Axis2D và Axis3D mà không đoán kiểu từ phím vật lý.
2. Phân biệt Started, Ongoing, Triggered, Completed và Canceled trong một cấu hình trigger cụ thể.
3. Tách việc lấy mẫu giá trị trục khỏi việc tích phân một tốc độ theo thời gian.
4. Viết cổng xác nhận một lần cho thao tác giữ nút, kể cả khi Triggered được gọi nhiều lần.
5. Dọn trạng thái ứng dụng khi ngừng nhận input mà không chờ một callback kết thúc chắc chắn sẽ tới.
6. Lập ma trận kiểm chứng phân biệt kết quả kỳ vọng, log quan sát và những ca chưa chạy.

Bài thuộc chương **Input và camera** của module Unreal Engine với Blueprint và C++. Ví dụ là một bàn đọc hiện vật ảo: người xem dịch điểm chọn trên mặt nhãn, xoay góc mô tả và giữ nút để ghi nhận một lần đọc. Không có thao tác với phần cứng bên ngoài, mạng hay cơ chế lưu tiến độ.

## 1. Phạm vi kỹ thuật và ba lớp dữ kiện

Mốc hướng dẫn là Unreal Engine 5.6, project C++ riêng **GalleryInputLab**, một local player ở Standalone. API ghim 5.5 được ghi rõ; cần đối chiếu header của engine thực tế. **Các tệp và ca thử dưới đây chưa được build hoặc chạy trong Unreal ở đây.** Bảng expected không phải log đã thu được.

| Lớp | Câu hỏi của người điều tra | Ví dụ |
| --- | --- | --- |
| Dữ liệu | Action trả kiểu và giá trị gì? | Pan là vector 2D |
| Trigger | Điều kiện đang được đánh giá ở giai đoạn nào? | Confirm còn Ongoing |
| Nghiệp vụ | Lệnh còn hợp lệ và được nhận không? | Bàn mở, chưa nhận lần giữ này |

Phím E không tự mang nghĩa “thành công”. Mapping đưa tín hiệu vào action, trigger đánh giá điều kiện, rồi ứng dụng xét hợp đồng. Fixture chỉ sửa dữ liệu mặt nhãn, không chuyển Pawn hay xử lý collision, để không trộn lỗi input với vận động/camera.

## 2. Hình dạng dữ liệu là một hợp đồng

### 2.1. Đọc theo action, không theo thiết bị

| Value Type trên asset | Getter C++ | Vai trò trong ví dụ |
| --- | --- | --- |
| Boolean | `Get<bool>()` | Điều kiện xác nhận |
| Axis1D | `Get<float>()` | Tốc độ xoay có dấu |
| Axis2D | `Get<FVector2D>()` | Hai thành phần dịch điểm chọn |
| Axis3D | `Get<FVector>()` | Ba thành phần khi thiết kế cần |

Epic mô tả các kiểu action này; chúng không được quyết định từ tên phím. Một phím một chiều có thể đi qua modifier để thành thành phần Y của action 2D. [Enhanced Input, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

Fixture dùng IA_LabelPan Axis2D, IA_LabelDial Axis1D và IA_LabelConfirm Boolean, là ba asset khác nhau. Đổi Value Type là thay interface: code, validation và ca thử phải được rà cùng nhau.

### 2.2. Get không thay validation

Kiểm tra đúng source, event và `GetValueType()` trước getter. `FInputActionValue` có getter, truy vấn loại, magnitude và chuỗi debug; generic getter không thay một hợp đồng kiểu do ứng dụng kiểm soát. Không dùng ConvertToType để che một asset cấu hình sai. [FInputActionValue, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/FInputActionValue?application_version=5.5)

Nếu sample mới sai, không chỉ return rồi để field rate cũ tiếp tục tác động. Adapter của bài xóa rate tương ứng khi từ chối.

### 2.3. Zero không luôn có nghĩa đã thả

API 5.5 của `FInputActionInstance` mô tả GetValue trả zero khi event hiện tại không phải Triggered. Vì vậy, bool false ở Ongoing không đủ kết luận người dùng nhả phím. Muốn nhớ giá trị cuối đã nhận, lưu snapshot lúc nhận; muốn dừng trục, chủ động zero ở đường kết thúc. [FInputActionInstance, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/FInputActionInstance?application_version=5.5)

GetElapsedTime phục vụ thời gian đánh giá, GetTriggeredTime phục vụ phần đã trigger; không hoán đổi chúng hoặc lấy một sample zero làm đồng hồ.

### 2.4. Đơn vị do ứng dụng quy định

Pan là rate chuẩn hóa, tốc độ 0.5 đơn vị nhãn/giây. Dial là rate chuẩn hóa, tốc độ 60 độ/giây. Offset mỗi thành phần ở [-1,1], yaw ở [-90,90]. Model chuẩn hóa độ dài Pan tối đa 1 trước tích phân.

Pan=(1,0), Step(1) từ zero cho X=0.5 theo model. Điều đó không hứa bấm bằng tay đúng một giây sẽ có số thập phân tuyệt đối giống nhau.

## 3. Giai đoạn của action và chính sách xác nhận

### 3.1. State khác event

Trigger đánh giá None/Ongoing/Triggered; event của action mô tả chuyển trạng thái. Started và Triggered có thể cùng frame, theo tài liệu enum. Với tổ hợp trigger, không được xem Completed luôn tương đương phím vật lý vừa nhả. [TriggerEvent, Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/TriggerEvent?application_version=5.5)

| Event | Vai trò trong fixture |
| --- | --- |
| Started | Mở lần thử, chưa commit |
| Ongoing | Cập nhật chỉ báo còn chờ |
| Triggered | Thử chấp nhận qua latch |
| Completed | Dọn indicator sau quá trình đã trigger |
| Canceled | Dọn lần thử chưa đạt, không tạo thành công |

Trang enum được sinh từ InputTriggers.h được dùng để tra nghĩa; bài không chạy Python.

### 3.2. Một cấu hình Hold cụ thể

Confirm có đúng một Hold trên **action**, threshold 0.6 giây, **Is One Shot=false**; mapping E không có trigger bổ sung. Hold có tùy chọn nhận một lần hoặc lặp khi còn giữ. [UInputTriggerHold, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerHold?application_version=5.5)

- Thả ở khoảng 0.2 giây: chưa nhận, đường Canceled dọn phần chờ.
- Vượt 0.6 giây rồi giữ tiếp: lần Triggered đầu nhận; những lần sau bị latch chặn.
- Nhả sau khi đạt: Completed dọn indicator, không trừ kết quả.

Không đòi callback đúng timestamp 0.600 hoặc đúng N frame. Nếu đổi sang one-shot hoặc HoldAndRelease, lập oracle mới; không giữ giả định Completed là key-up trong mọi cấu hình.

### 3.3. Kết thúc không phải Undo

Started chỉ chuẩn bị. Triggered hợp lệ tăng count. Completed/Canceled kết thúc phần tạm, không tự hoàn tác một kết quả đã nhận. Cộng ở Started rồi trừ ở Canceled làm các đường đóng/context removal khó chứng minh hơn; bài giữ đúng một cổng commit.

## 4. Sản phẩm mẫu: bàn đọc nhãn

Sản phẩm là bộ code native cộng ba Input Action, một Mapping Context, một Blueprint Controller, một Blueprint GameMode và một map trống.

### 4.1. Dữ kiện và bất biến

Ban đầu offset=(0,0), yaw=0, accepted=0, canceled=0, holding=false, progress=0. Model không giữ UObject. Controller sở hữu field model bằng giá trị.

Bất biến cần giữ:

1. Chỉ Controller local trong Standalone mở bàn.
2. Chỉ đọc Pan/Dial bằng getter đúng kiểu ở Triggered.
3. Một frame chỉ tích phân Pan/Dial một lần trong Tick của Controller.
4. Xác nhận chỉ tăng trong Triggered hợp lệ của Confirm.
5. Nhiều Triggered cùng một lần giữ chỉ tăng count một lần.
6. End event xóa phần chờ, không xóa số kết quả đã nhận.
7. StopInput xóa input đang giữ dù không nhận Completed/Canceled.
8. Chỉ gỡ Mapping Context mà fixture này đã thêm.
9. Mở lại bàn là một ca model mới, không cộng dồn expected từ lượt trước.
10. Không có SaveGame, RPC, tự tạo PlayerState hoặc xử lý input khi pause trong phạm vi mẫu.

### 4.2. Luồng xử lý

```mermaid
flowchart TD
    Setup["Đủ asset và binding"] --> Local{"Standalone và có local player"}
    Local -->|Có| Open["Mở model và thêm context riêng"]
    Local -->|Không| Reject["Từ chối setup"]
    Open --> Event{"Nhận callback nào"}
    Event -->|Pan hoặc Dial Triggered| Type{"Đúng kiểu và số hữu hạn"}
    Type -->|Có| Store["Lưu tốc độ chuẩn hóa"]
    Type -->|Không| Zero["Xóa tốc độ của trục lỗi"]
    Store --> Tick["Tick tích phân một lần"]
    Zero --> Tick
    Event -->|Confirm Started| Attempt["Mở lần thử và xóa latch"]
    Event -->|Confirm Ongoing| Progress["Cập nhật tiến độ trình bày"]
    Event -->|Confirm Triggered| Gate{"Lần thử mở và chưa nhận"}
    Gate -->|Có| Commit["Tăng count một lần"]
    Gate -->|Không| Ignore["Không tăng thêm"]
    Event -->|Completed hoặc Canceled| Finish["Dọn trạng thái tạm"]
    Open -->|Stop hoặc EndPlay| Stop["Khóa nhận rồi gỡ context và zero input"]
```

### 4.3. Một lựa chọn có chủ đích: không dùng mouse delta

WASD và Q/R trong ví dụ biểu diễn **rate**. Nếu dùng mouse delta, dữ kiện có thể đã là lượng thay đổi của một frame và đơn vị cần được xác định lại. Nhân thêm DeltaSeconds một cách máy móc có thể làm độ nhạy phụ thuộc tốc độ khung hình theo cách ngược mong muốn.

Không thay mapping Q/R bằng MouseX rồi báo fixture còn cùng hợp đồng. Thay thiết bị có thể giữ nguyên ý định, nhưng phải rà cả ý nghĩa đơn vị, modifier và cách tích phân.

## 5. Tệp model native: tách ý nghĩa khỏi đường nhận input

Tạo project C++ Blank thử nghiệm tên `GalleryInputLab`. Trong module game, tạo năm tệp ở mục 5–7. Macro export trong mẫu là `GALLERYINPUTLAB_API`; thay đúng macro nếu module của bạn có tên khác.

Trong `GalleryInputLab.Build.cs`, danh sách dependency cần có:

```csharp
PublicDependencyModuleNames.AddRange(new string[]
{
    "Core",
    "CoreUObject",
    "Engine",
    "InputCore",
    "EnhancedInput"
});
```

Không chép nguyên dòng này lần nữa nếu module đã có các tên ấy. Đây là phần dependency của module hiện có, không phải một Build.cs hoàn chỉnh thay thế mọi thiết lập dự án.

### 5.1. GalleryInputModel.h

```cpp
#pragma once

#include "CoreMinimal.h"

struct FGalleryInputModel
{
    FVector2D PanInput = FVector2D::ZeroVector;
    FVector2D Offset = FVector2D::ZeroVector;
    float DialInput = 0.0f;
    float YawDegrees = 0.0f;

    bool bHolding = false;
    bool bAcceptedThisAttempt = false;
    float Progress = 0.0f;
    int32 Accepted = 0;
    int32 Canceled = 0;

    void Reset()
    {
        *this = FGalleryInputModel();
    }

    void ClearVolatile()
    {
        PanInput = FVector2D::ZeroVector;
        DialInput = 0.0f;
        bHolding = false;
        bAcceptedThisAttempt = false;
        Progress = 0.0f;
    }

    void SetPan(const FVector2D& In)
    {
        if (!FMath::IsFinite(In.X) || !FMath::IsFinite(In.Y))
        {
            PanInput = FVector2D::ZeroVector;
            return;
        }

        PanInput = In.GetClampedToMaxSize(1.0);
    }

    void SetDial(float In)
    {
        DialInput = FMath::IsFinite(In)
            ? FMath::Clamp(In, -1.0f, 1.0f)
            : 0.0f;
    }

    void Step(float DeltaSeconds)
    {
        if (!FMath::IsFinite(DeltaSeconds) || DeltaSeconds <= 0.0f)
        {
            return;
        }

        constexpr double PanRate = 0.5;
        constexpr float DialRate = 60.0f;

        Offset += PanInput * (PanRate * DeltaSeconds);
        Offset.X = FMath::Clamp(Offset.X, -1.0, 1.0);
        Offset.Y = FMath::Clamp(Offset.Y, -1.0, 1.0);
        YawDegrees = FMath::Clamp(
            YawDegrees + DialInput * DialRate * DeltaSeconds,
            -90.0f,
            90.0f);
    }

    void BeginAttempt()
    {
        // Repeated Started does not reset an already-open attempt.
        if (bHolding)
        {
            return;
        }

        bHolding = true;
        bAcceptedThisAttempt = false;
        Progress = 0.0f;
    }

    void UpdateProgress(float ElapsedSeconds)
    {
        if (!bHolding || !FMath::IsFinite(ElapsedSeconds))
        {
            return;
        }

        Progress = FMath::Clamp(ElapsedSeconds / 0.6f, 0.0f, 1.0f);
    }

    bool Accept(bool bActuated)
    {
        if (!bHolding || bAcceptedThisAttempt || !bActuated)
        {
            return false;
        }

        if (Accepted == MAX_int32)
        {
            return false;
        }

        ++Accepted;
        bAcceptedThisAttempt = true;
        Progress = 1.0f;
        return true;
    }

    void FinishAttempt(bool bWasCanceled)
    {
        if (bHolding
            && bWasCanceled
            && !bAcceptedThisAttempt
            && Canceled < MAX_int32)
        {
            ++Canceled;
        }

        bHolding = false;
        bAcceptedThisAttempt = false;
        Progress = 0.0f;
    }
};
```

### 5.2. Cách đọc model

Model không đánh giá Hold. Harness gọi Accept(true) chỉ chứng minh latch/count, không chứng minh thời gian input. Progress là trình bày, không tự commit ở Tick. ClearVolatile giữ kết quả đã tích lũy, Reset mở ca mới. Clamp Pan giới hạn tốc độ; clamp Offset giới hạn vùng, là hai việc khác nhau. Counter đầy bị từ chối, không wrap.

## 6. Controller: adapter có kiểu và có quyền kết thúc

### 6.1. GalleryActionReaderController.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "InputActionValue.h"
#include "GalleryInputModel.h"
#include "GalleryActionReaderController.generated.h"

class UInputAction;
class UInputMappingContext;
class UEnhancedInputLocalPlayerSubsystem;
struct FInputActionInstance;

UCLASS()
class GALLERYINPUTLAB_API AGalleryActionReaderController
    : public APlayerController
{
    GENERATED_BODY()

public:
    AGalleryActionReaderController();

    UFUNCTION(BlueprintCallable, Category = "Gallery Input")
    bool RetryStartInput();

    UFUNCTION(BlueprintCallable, Category = "Gallery Input")
    void StopInput();

    UFUNCTION(BlueprintPure, Category = "Gallery Input")
    FString DescribePanel() const;

protected:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input")
    TObjectPtr<UInputMappingContext> GalleryContext = nullptr;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input")
    TObjectPtr<UInputAction> PanAction = nullptr;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input")
    TObjectPtr<UInputAction> DialAction = nullptr;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input")
    TObjectPtr<UInputAction> ConfirmAction = nullptr;

    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> InstalledOn;
    FGalleryInputModel Model;
    bool bBeginPlayReached = false;
    bool bBindingsReady = false;
    bool bPanelOpen = false;
    bool bOwnsContextRequest = false;
    bool bEnding = false;
    int32 ConfirmTriggeredCallbacks = 0;
    FString LastStatus = TEXT("NOT_STARTED");
    FString LastConfirmEvent = TEXT("None");

    bool ValidateAssets(FString& OutReason) const;
    bool CanProcess() const;
    bool IsSource(
        const FInputActionInstance& Instance,
        const UInputAction* Expected) const;
    bool ReadTyped(
        const FInputActionInstance& Instance,
        const UInputAction* Expected,
        EInputActionValueType Type,
        FInputActionValue& OutValue);
    void Trace(
        const TCHAR* Label,
        const FInputActionInstance& Instance) const;

    void OnPan(const FInputActionInstance& Instance);
    void OnPanEnd(const FInputActionInstance& Instance);
    void OnDial(const FInputActionInstance& Instance);
    void OnDialEnd(const FInputActionInstance& Instance);

    void OnConfirmStarted(const FInputActionInstance& Instance);
    void OnConfirmOngoing(const FInputActionInstance& Instance);
    void OnConfirmTriggered(const FInputActionInstance& Instance);
    void OnConfirmCompleted(const FInputActionInstance& Instance);
    void OnConfirmCanceled(const FInputActionInstance& Instance);
};
```

Asset được giữ qua property trên Blueprint defaults. InstalledOn là observer tới subsystem đã cài; các flag chỉ mô tả công việc fixture đã làm, không chứng nhận callback thực đã tới.

### 6.2. GalleryActionReaderController.cpp: setup và quyền sở hữu

```cpp
#include "GalleryActionReaderController.h"

#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedInputSubsystemInterface.h"
#include "InputAction.h"
#include "InputMappingContext.h"
#include "InputTriggers.h"

AGalleryActionReaderController::AGalleryActionReaderController()
{
    PrimaryActorTick.bCanEverTick = true;
}

bool AGalleryActionReaderController::ValidateAssets(
    FString& OutReason) const
{
    OutReason.Reset();

    if (!IsValid(GalleryContext)
        || !IsValid(PanAction)
        || !IsValid(DialAction)
        || !IsValid(ConfirmAction))
    {
        OutReason = TEXT("MISSING_ASSET");
        return false;
    }

    if (PanAction == DialAction
        || PanAction == ConfirmAction
        || DialAction == ConfirmAction)
    {
        OutReason = TEXT("ACTION_ASSETS_MUST_BE_DISTINCT");
        return false;
    }

    if (PanAction->ValueType != EInputActionValueType::Axis2D
        || DialAction->ValueType != EInputActionValueType::Axis1D
        || ConfirmAction->ValueType != EInputActionValueType::Boolean)
    {
        OutReason = TEXT("VALUE_TYPE_MISMATCH");
        return false;
    }

    return true;
}

void AGalleryActionReaderController::BeginPlay()
{
    Super::BeginPlay();
    bBeginPlayReached = true;
    RetryStartInput();
}

void AGalleryActionReaderController::SetupInputComponent()
{
    Super::SetupInputComponent();

    if (bBindingsReady || bEnding)
    {
        return;
    }

    FString Reason;
    UEnhancedInputComponent* Enhanced =
        Cast<UEnhancedInputComponent>(InputComponent);

    if (!Enhanced || !ValidateAssets(Reason))
    {
        LastStatus = Enhanced ? Reason : TEXT("WRONG_INPUT_COMPONENT");
        return;
    }

    Enhanced->BindAction(
        PanAction, ETriggerEvent::Triggered,
        this, &ThisClass::OnPan);
    Enhanced->BindAction(
        PanAction, ETriggerEvent::Completed,
        this, &ThisClass::OnPanEnd);
    Enhanced->BindAction(
        PanAction, ETriggerEvent::Canceled,
        this, &ThisClass::OnPanEnd);

    Enhanced->BindAction(
        DialAction, ETriggerEvent::Triggered,
        this, &ThisClass::OnDial);
    Enhanced->BindAction(
        DialAction, ETriggerEvent::Completed,
        this, &ThisClass::OnDialEnd);
    Enhanced->BindAction(
        DialAction, ETriggerEvent::Canceled,
        this, &ThisClass::OnDialEnd);

    Enhanced->BindAction(
        ConfirmAction, ETriggerEvent::Started,
        this, &ThisClass::OnConfirmStarted);
    Enhanced->BindAction(
        ConfirmAction, ETriggerEvent::Ongoing,
        this, &ThisClass::OnConfirmOngoing);
    Enhanced->BindAction(
        ConfirmAction, ETriggerEvent::Triggered,
        this, &ThisClass::OnConfirmTriggered);
    Enhanced->BindAction(
        ConfirmAction, ETriggerEvent::Completed,
        this, &ThisClass::OnConfirmCompleted);
    Enhanced->BindAction(
        ConfirmAction, ETriggerEvent::Canceled,
        this, &ThisClass::OnConfirmCanceled);

    bBindingsReady = true;
    RetryStartInput();
}

bool AGalleryActionReaderController::RetryStartInput()
{
    if (bPanelOpen)
    {
        return true;
    }

    if (bEnding || !bBeginPlayReached || !bBindingsReady)
    {
        LastStatus = TEXT("WAITING_FOR_LOCAL_SETUP");
        return false;
    }

    UWorld* World = GetWorld();
    if (!World
        || World->GetNetMode() != NM_Standalone
        || !IsLocalController())
    {
        LastStatus = TEXT("OUTSIDE_STANDALONE_SCOPE");
        return false;
    }

    FString Reason;
    if (!ValidateAssets(Reason))
    {
        LastStatus = Reason;
        return false;
    }

    ULocalPlayer* LocalPlayer = GetLocalPlayer();
    UEnhancedInputLocalPlayerSubsystem* Subsystem = LocalPlayer
        ? LocalPlayer->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>()
        : nullptr;

    if (!Subsystem)
    {
        LastStatus = TEXT("NO_LOCAL_INPUT_SUBSYSTEM");
        return false;
    }

    // GalleryContext is dedicated to this controller fixture.
    // No other caller may install or remove the same context.
    Model.Reset();
    ConfirmTriggeredCallbacks = 0;
    LastConfirmEvent = TEXT("None");
    InstalledOn = Subsystem;
    bOwnsContextRequest = true;
    bPanelOpen = true;

    FModifyContextOptions Options;
    Options.bIgnoreAllPressedKeysUntilRelease = true;
    Options.bForceImmediately = false;
    Subsystem->AddMappingContext(GalleryContext, 10, Options);

    LastStatus = TEXT("OPEN_CONTEXT_REQUESTED");
    return true;
}

void AGalleryActionReaderController::StopInput()
{
    // Close the application gate before asking input to rebuild.
    bPanelOpen = false;
    Model.ClearVolatile();

    if (bOwnsContextRequest)
    {
        if (UEnhancedInputLocalPlayerSubsystem* Subsystem = InstalledOn.Get())
        {
            if (IsValid(GalleryContext))
            {
                FModifyContextOptions Options;
                Options.bForceImmediately = false;
                Subsystem->RemoveMappingContext(GalleryContext, Options);
            }
        }
    }

    bOwnsContextRequest = false;
    InstalledOn.Reset();
    LastStatus = TEXT("STOPPED");
}

bool AGalleryActionReaderController::CanProcess() const
{
    const UWorld* World = GetWorld();
    return bPanelOpen
        && !bEnding
        && bBindingsReady
        && World
        && World->GetNetMode() == NM_Standalone
        && IsLocalController();
}

void AGalleryActionReaderController::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (bPanelOpen && !CanProcess())
    {
        StopInput();
        return;
    }

    if (CanProcess())
    {
        Model.Step(DeltaSeconds);
    }
}

void AGalleryActionReaderController::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEnding = true;
    StopInput();
    Super::EndPlay(EndPlayReason);
}
```

Binding dùng overload instance handler của Epic, không cần UFUNCTION cho từng handler native. [BindAction, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/BindAction?application_version=5.5)

Cả BeginPlay và SetupInputComponent thử mở, chỉ đi tiếp khi đủ flag. Nếu subsystem chưa có, RetryStartInput cho phép thử khi đã xác nhận readiness; nó không hot-rebind defaults bị sửa. Asset lỗi thì sửa và mở phiên mới.

AddMappingContext nhận context/priority/options, không trả kết quả “đã nhận input”. Ca nền không có context tranh phím. [AddMappingContext, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5)

Options yêu cầu bỏ qua phím đang giữ khi rebuild và không ép rebuild đồng bộ. Trang hiện hành hiển thị UE 5.9; đối chiếu EnhancedInputSubsystemInterface.h của engine thực, không coi đó là chứng nhận build 5.6. [FModifyContextOptions](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions)

Không ClearAllMappings. Context của fixture có đúng một chủ; chia sẻ context cần quản lý quyền riêng, không thêm bool ở nhiều caller rồi giả RemoveMappingContext có reference counting.

### 6.3. GalleryActionReaderController.cpp: đọc trục và theo dõi event

Nối tiếp cùng tệp .cpp:

```cpp
bool AGalleryActionReaderController::IsSource(
    const FInputActionInstance& Instance,
    const UInputAction* Expected) const
{
    return IsValid(Expected) && Instance.GetSourceAction() == Expected;
}

bool AGalleryActionReaderController::ReadTyped(
    const FInputActionInstance& Instance,
    const UInputAction* Expected,
    EInputActionValueType Type,
    FInputActionValue& OutValue)
{
    if (!CanProcess()
        || !IsSource(Instance, Expected)
        || Instance.GetTriggerEvent() != ETriggerEvent::Triggered)
    {
        LastStatus = TEXT("SAMPLE_OUTSIDE_CONTRACT");
        return false;
    }

    OutValue = Instance.GetValue();
    if (OutValue.GetValueType() != Type)
    {
        LastStatus = TEXT("SAMPLE_VALUE_TYPE_MISMATCH");
        return false;
    }

    return true;
}

void AGalleryActionReaderController::OnPan(
    const FInputActionInstance& Instance)
{
    FInputActionValue Value;
    if (!ReadTyped(
        Instance, PanAction, EInputActionValueType::Axis2D, Value))
    {
        Model.SetPan(FVector2D::ZeroVector);
        return;
    }

    Model.SetPan(Value.Get<FVector2D>());
}

void AGalleryActionReaderController::OnPanEnd(
    const FInputActionInstance& Instance)
{
    if (CanProcess() && IsSource(Instance, PanAction))
    {
        Model.SetPan(FVector2D::ZeroVector);
    }
}

void AGalleryActionReaderController::OnDial(
    const FInputActionInstance& Instance)
{
    FInputActionValue Value;
    if (!ReadTyped(
        Instance, DialAction, EInputActionValueType::Axis1D, Value))
    {
        Model.SetDial(0.0f);
        return;
    }

    Model.SetDial(Value.Get<float>());
}

void AGalleryActionReaderController::OnDialEnd(
    const FInputActionInstance& Instance)
{
    if (CanProcess() && IsSource(Instance, DialAction))
    {
        Model.SetDial(0.0f);
    }
}

void AGalleryActionReaderController::OnConfirmStarted(
    const FInputActionInstance& Instance)
{
    if (!CanProcess() || !IsSource(Instance, ConfirmAction))
    {
        return;
    }

    Model.BeginAttempt();
    LastConfirmEvent = TEXT("Started");
    Trace(TEXT("Started"), Instance);
}

void AGalleryActionReaderController::OnConfirmOngoing(
    const FInputActionInstance& Instance)
{
    if (!CanProcess() || !IsSource(Instance, ConfirmAction))
    {
        return;
    }

    Model.UpdateProgress(Instance.GetElapsedTime());
    LastConfirmEvent = TEXT("Ongoing");
}

void AGalleryActionReaderController::OnConfirmTriggered(
    const FInputActionInstance& Instance)
{
    FInputActionValue Value;
    if (!ReadTyped(
        Instance, ConfirmAction, EInputActionValueType::Boolean, Value))
    {
        Model.FinishAttempt(false);
        return;
    }

    if (ConfirmTriggeredCallbacks < MAX_int32)
    {
        ++ConfirmTriggeredCallbacks;
    }

    LastConfirmEvent = TEXT("Triggered");
    if (Model.Accept(Value.Get<bool>()))
    {
        LastStatus = TEXT("CONFIRM_ACCEPTED");
        Trace(TEXT("Accepted"), Instance);
    }
}

void AGalleryActionReaderController::OnConfirmCompleted(
    const FInputActionInstance& Instance)
{
    if (!CanProcess() || !IsSource(Instance, ConfirmAction))
    {
        return;
    }

    Model.FinishAttempt(false);
    LastConfirmEvent = TEXT("Completed");
    Trace(TEXT("Completed"), Instance);
}

void AGalleryActionReaderController::OnConfirmCanceled(
    const FInputActionInstance& Instance)
{
    if (!CanProcess() || !IsSource(Instance, ConfirmAction))
    {
        return;
    }

    Model.FinishAttempt(true);
    LastConfirmEvent = TEXT("Canceled");
    Trace(TEXT("Canceled"), Instance);
}

void AGalleryActionReaderController::Trace(
    const TCHAR* Label,
    const FInputActionInstance& Instance) const
{
    const FInputActionValue Value = Instance.GetValue();

    UE_LOG(LogTemp, Display,
        TEXT("[GalleryInput] %s source=%s value=%s elapsed=%.3f triggered=%.3f %s"),
        Label,
        *GetNameSafe(Instance.GetSourceAction()),
        *Value.ToString(),
        Instance.GetElapsedTime(),
        Instance.GetTriggeredTime(),
        *DescribePanel());
}

FString AGalleryActionReaderController::DescribePanel() const
{
    return FString::Printf(
        TEXT("open=%d status=%s pan=(%.3f,%.3f) dial=%.3f offset=(%.3f,%.3f) yaw=%.3f holding=%d progress=%.3f accepted=%d canceled=%d triggeredCallbacks=%d lastConfirm=%s"),
        bPanelOpen ? 1 : 0,
        *LastStatus,
        Model.PanInput.X,
        Model.PanInput.Y,
        Model.DialInput,
        Model.Offset.X,
        Model.Offset.Y,
        Model.YawDegrees,
        Model.bHolding ? 1 : 0,
        Model.Progress,
        Model.Accepted,
        Model.Canceled,
        ConfirmTriggeredCallbacks,
        *LastConfirmEvent);
}
```

### 6.4. Đọc đường dữ liệu

Handler Pan/Dial chỉ giữ rate; Tick tích phân một lần. Code không hứa thứ tự input/Tick giống hệt mọi target, nên ca thời gian thực cần dung sai có lý do.

Adapter kiểm tra identity/event/type; sample sai xóa rate thay vì giữ mẫu cũ. TriggeredCallbacks có thể lớn hơn Accepted vì latch; hai số cố ý khác nhau.

Trace đọc value để chẩn đoán, nhưng chỉ nhánh Triggered dùng nó cho nghiệp vụ. Zero ở sự kiện khác không là raw key state.

## 7. GameMode tối thiểu và cấu hình asset

### 7.1. GalleryActionReaderMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryActionReaderMode.generated.h"

UCLASS()
class GALLERYINPUTLAB_API AGalleryActionReaderMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryActionReaderMode();
};
```

### 7.2. GalleryActionReaderMode.cpp

```cpp
#include "GalleryActionReaderMode.h"
#include "GalleryActionReaderController.h"

AGalleryActionReaderMode::AGalleryActionReaderMode()
{
    PlayerControllerClass = AGalleryActionReaderController::StaticClass();
    DefaultPawnClass = nullptr;
}
```

Đây là ca đọc input local, không cần Pawn có mesh. Controller class ở Blueprint mode vẫn phải chọn đúng Blueprint con đã gán asset; lớp native ở constructor chỉ là giá trị fallback, không biết các asset bạn tạo trong Content Browser.

### 7.3. Tạo action với một nguồn cấu hình trigger

Tạo `/Game/GalleryInput/` với ba action và context:

| Asset | Value Type | Triggers trên action | Modifiers trên action |
| --- | --- | --- | --- |
| IA_LabelPan | Axis2D | Rỗng | Rỗng |
| IA_LabelDial | Axis1D | Rỗng | Rỗng |
| IA_LabelConfirm | Boolean | Một Hold, 0.6 giây, Is One Shot=false | Rỗng |

Tạo `IMC_LabelReader` với cấu hình dưới. “Rỗng” trong cột trigger nghĩa là không có trigger bổ sung ở mapping.

| Action | Phím | Modifier trên mapping | Trigger mapping |
| --- | --- | --- | --- |
| IA_LabelPan | D | Rỗng | Rỗng |
| IA_LabelPan | A | Negate | Rỗng |
| IA_LabelPan | W | Swizzle Input Axis Values: YXZ | Rỗng |
| IA_LabelPan | S | Negate, rồi Swizzle YXZ | Rỗng |
| IA_LabelDial | R | Rỗng | Rỗng |
| IA_LabelDial | Q | Negate | Rỗng |
| IA_LabelConfirm | E | Rỗng | Rỗng |

Không dùng đồng thời phím đối nhau trong baseline. Cách nhiều mapping cùng góp vào một action còn phụ thuộc cấu hình accumulation và phiên bản; bài không dùng W+S để chứng minh kết quả nhất định phải bằng zero. Nếu bổ sung ca đó, ghi rõ Accumulation Behavior thực tế và nguồn primary tương ứng.

### 7.4. Tạo Blueprint, map và đường xem

1. Bật plugin Enhanced Input nếu project chưa bật.
2. Kiểm tra Project Settings dùng Enhanced Player Input và Enhanced Input Component cho ca thử.
3. Tích hợp năm tệp, sửa macro module, build để UHT nhận các lớp.
4. Tạo Blueprint con của Controller tên `BP_LabelReaderController`.
5. Trong Class Defaults, gán đủ context và ba action vào đúng field.
6. Tạo `BP_LabelReaderMode` từ mode native; chọn PlayerController Class là Blueprint ở bước 4.
7. Tạo map trống `L_LabelReaderLab`, chọn mode ấy trong World Settings rồi lưu.
8. Chạy **Standalone**, một local player; bảo đảm cửa sổ game có focus.
9. Từ Level Blueprint có thể lấy PlayerController, cast đúng lớp và gọi DescribePanel để Print String theo timer 0,2 giây.
10. Timer chỉ đọc. Khi Level kết thúc, dọn timer của Level; không gọi Reset hoặc Accept từ đường hiển thị.

## 8. Ma trận nghiệm thu: phân loại chứng cứ

### 8.1. Model không phải input engine

Harness gọi model chỉ kiểm tra quy tắc với đầu vào đã chọn. Ca engine còn phải đi qua asset, mapping, modifier, trigger, LocalPlayer và callback. Gọi Accept(true) trực tiếp không chứng minh đã giữ E đủ ngưỡng.

Các ca M độc lập từ model mới; float có thể dùng dung sai 0.001 cho số minh họa, không so bằng chuỗi in ba chữ số.

| Mã | Đầu vào model | Kỳ vọng |
| --- | --- | --- |
| M01 | SetPan(1,0); Step(1) | Offset=(0.5,0) |
| M02 | SetDial(-0.5); Step(1) | Yaw=-30 |
| M03 | SetPan(1,1); Step(1) | Offset xấp xỉ (0.353553,0.353553) |
| M04 | SetDial(1); Step(2) | Yaw chặn tại 90 |
| M05 | BeginAttempt; UpdateProgress(0.2); FinishAttempt(true) | Accepted=0, Canceled=1, holding=false, progress=0 |
| M06 | BeginAttempt; Accept(true) hai lần | Bool true/false, Accepted=1 |
| M07 | Tiếp M06, FinishAttempt(false) | Accepted vẫn 1, Canceled=0 |
| M08 | Accept(true) không BeginAttempt | False, không tăng |
| M09 | SetPan(1,0); ClearVolatile; Step(1) | Offset không đổi |
| M10 | BeginAttempt; Accept(false); FinishAttempt(true) | Accepted=0, Canceled=1 |
| M11 | SetDial(1); Step(0); Step(-1) | Yaw zero |
| M12 | BeginAttempt hai lần; Accept(true) | Accepted=1 |

M03 là vector được đưa trực tiếp vào model, không chứng minh W+D trong mọi Accumulation Behavior tạo đúng cùng vector. M09 chứng minh rate đã dọn, không đòi ClearVolatile trả offset về tâm.

### 8.2. Ca tích hợp với cấu hình nền

Mỗi ca I bắt đầu mở bàn mới, thả mọi phím, trừ khi ghi nối tiếp.

| Mã | Thao tác | Kỳ vọng cần thu bằng chứng |
| --- | --- | --- |
| I01 | Setup đúng, Standalone | OPEN_CONTEXT_REQUESTED; sau input mới có callback đúng source |
| I02 | Giữ rồi thả D | Pan.X dương; end đưa PanInput về zero; offset ngừng tăng |
| I03 | E khoảng 0.2 giây rồi nhả | Accepted=0, Canceled=1, holding=false |
| I04 | E vượt 0.6 giây và giữ tiếp | Accepted=1 dù TriggeredCallbacks có thể lớn hơn 1 |
| I05 | Nối I04, nhả E | Completed dọn phần tạm, không giảm Accepted |
| I06 | Nối I05, giữ đủ lần nữa | Accepted thêm đúng 1 |
| I07 | Q rồi nhả; R rồi nhả | Rate âm/dương, end về zero |
| I08 | Pan defaults là asset Axis1D | VALUE_TYPE_MISMATCH; dừng trước ca Pan runtime |
| I09 | Thiếu một asset | Setup bị từ chối; chưa kết luận trigger lỗi |
| I10 | Stop khi PanInput khác zero | Đóng panel, zero rates, offset không còn tăng do fixture |
| I11 | Stop giữa lần Confirm còn chờ | Holding/progress dọn, không cộng Accepted |
| I12 | Stop rồi RetryStart khi E còn giữ | Nhả và nhấn mới theo policy rebuild; lưu options thực |
| I13 | Chạy môi trường multiplayer | Guard từ chối, không nghiệm thu networking |
| I14 | Phiên mới | Model zero, không trộn Controller cũ |
| I15 | Đổi Hold sang one-shot, ca nghiên cứu riêng | Ghi chuỗi thực, không dùng I04/I05 không đổi |

I11 không giả Canceled của engine, nên counter Canceled không tự tăng. Muốn thống kê “đóng bởi modal”, thêm loại nguyên nhân nghiệp vụ riêng. I12 cần đối chiếu options trong engine thực; không xóa field không biên dịch rồi báo đã đạt cùng yêu cầu.

### 8.3. Hồ sơ chưa chạy và cổng dừng

| Cổng | Chứng cứ cần thu | Hiện có |
| --- | --- | --- |
| Build/UHT | Năm tệp, dependency, macro và lỗi đầu tiên | NOT RUN |
| Cấu hình | ValueType, trigger action/mapping, modifiers, engine build | NOT RUN |
| Model | Bool/count/value từng M, ghi rõ harness | NOT RUN |
| Callback | Source, event, elapsed, count của I03–I06 | NOT RUN |
| Trục | Rate/offset/yaw, thời gian và dung sai | NOT RUN |
| Cleanup/lượt mới | Context đúng chủ, zero input, phiên mới | NOT RUN |

Biên bản tối thiểu: engine patch/build, target, map, class Controller/InputComponent thực, case ID, expected, observed, bước đầu lệch. **Tất cả cổng hiện là NOT RUN.** Build lỗi thì dừng runtime, không chạy binary cũ để điền kết quả mã mới. Sai focus/input mode thì chưa có baseline hợp lệ.

Không yêu cầu Ongoing có N dòng. Tần suất callback là dữ kiện chẩn đoán; điều cần chứng minh là chờ chưa commit, đạt thì nhận một lần, đóng thì không mang rate/lần thử cũ đi tiếp.

### 8.4. Đóng hồ sơ theo đúng mức bằng chứng

Giữ engine patch/build, target/configuration, map và class Controller/InputComponent của đúng lượt. Ghi riêng cấu hình action với cấu hình mapping: một Hold thứ hai ở mapping làm ca thực tế không còn đúng I03–I06 đã đặc tả. Phiếu model phải ghi rõ hàm đã gọi và kết quả; phiếu input phải có thao tác thiết bị cùng trace của action instance. Không biến một event tự gọi trong harness thành dấu vết engine đã phát event ấy.

Khi đọc trace, phân biệt ba kết luận: source/event/type đúng là chứng cứ adapter; Accepted tăng đúng một là chứng cứ cổng nghiệp vụ; độ dài khoảng giữ là điều kiện của ca tích hợp cần ghi riêng. Trình bày progress tới 1 hoặc thấy elapsed xấp xỉ 0,6 không thay được việc đối chiếu kết quả tại Triggered. Với cấu hình Hold lặp, không lấy số callback làm số lượt xác nhận và không áp thứ tự kết thúc ấy sang ca one-shot I15.

Build/UHT chưa đạt thì giữ mọi cổng runtime ở NOT RUN. Nếu sửa Value Type, trigger hoặc options rebuild, ghi cấu hình mới và mở phiên mới thay vì dùng binary/defaults cũ để điền phiếu. Nếu không tạo được điều kiện Stop lúc còn giữ, chưa có bằng chứng I11/I12; không giả một Completed/Canceled để làm ca trông đầy đủ. Khi một bước lệch, giữ lỗi đầu tiên cùng snapshot thực, không reset model rồi chỉ chụp trạng thái cuối.

## 9. Lựa chọn thiết kế và ngoại lệ

1. **Kiểu được kiểm tra ở adapter:** defaults phát hiện lỗi trước mở, sample gate bảo vệ đường hiện hành. Model chỉ nhận dữ liệu native; Widget không tự cast hoặc sửa cấu hình.
2. **Trigger khác latch:** Hold xét thời gian, latch xét một kết quả mỗi attempt. Nếu muốn lặp nghiệp vụ mỗi 0.3 giây, cần lịch/quy tắc mới, không dùng số callback theo frame.
3. **Rate có một nơi tích phân:** Tick sở hữu đơn vị và clamp. Mouse delta hoặc lệnh rời rạc cần hợp đồng khác; không nhân DeltaSeconds theo thói quen.
4. **Đóng gate trước gỡ context:** Stop tự dọn, không chờ end event. Fixture không xử lý mọi thông báo focus của platform; modal/lifecycle mới phải gọi đường đóng phù hợp và có ca riêng.
5. **Chỉ dọn phần mình sở hữu:** context độc quyền cho fixture, subsystem được lưu từ lần cài. Chia sẻ context cần thiết kế quản lý khác, không giả RemoveMappingContext có reference counting.
6. **Từ chối có nguyên nhân:** thiếu asset/sai component/chưa có LocalPlayer là lỗi setup. Triggered tới nhưng không có attempt mở là lỗi trình tự. Không ép EnableInput ở nhiều Actor để che cả hai.

Ngoại lệ phải giữ: Stop giữa lần giữ không tạo kết quả và không giả end event; Start khi binding chưa sẵn sàng trả false; config lỗi không được sửa bằng ConvertToType. Nếu sản phẩm cần hot-rebind, multiplayer hoặc input khi pause, đó là thay đổi phạm vi cần thiết kế và kiểm chứng riêng.

### 9.1. Bàn giao một vòng sử dụng và các nhánh từ chối

Bộ đầu ra gồm năm tệp hoàn chỉnh ở mục 5–7, dependency trong module hiện có, ba IA, IMC_LabelReader, hai Blueprint và map theo mục 7.4, cùng hồ sơ M/I ở mục 8. Các đoạn ở mục 6.2 và 6.3 nối vào **cùng một** implementation Controller; không biên dịch chúng thành hai lớp điều phối độc lập. Asset và binary vẫn cần được người học tạo/build, không có sản phẩm engine đã chạy sẵn trong bài.

Một vòng baseline có thể dùng I04 → I05 → I06 trên cùng bàn mới: giữ E vượt ngưỡng, tiếp tục giữ, nhả rồi giữ đủ lần nữa. Kết quả kỳ vọng là Accepted lần lượt 1, 1, 2; Canceled vẫn 0, dù TriggeredCallbacks có thể lớn hơn Accepted. I03 là ca riêng từ model mới: nhả sớm cho Accepted=0/Canceled=1. Không cộng Canceled của I03 vào baseline rồi so với oracle mới. Ca Pan/Dial cũng cần đầu vào và thời lượng riêng; count Confirm không chứng minh đơn vị tích phân trục.

Sáu lựa chọn ở mục 9 giữ sáu trách nhiệm tách biệt. Model native giúp đối chiếu số học nhưng không thay trigger engine; adapter bảo vệ interface nhưng không sửa asset sai; latch chặn nhận lặp nhưng không đo thời gian Hold. Một nơi tích phân tránh ghi đôi, còn context riêng và đường Stop chủ động giới hạn quyền dọn. Đổi một trách nhiệm, như cho Widget tự Accept hoặc thêm nơi tích phân, là đổi hợp đồng chứ không phải một cách hiển thị khác.

**Ngoại lệ trước mở:** thiếu asset, sai Value Type hoặc chưa có binding/local subsystem làm đường mở trả false; chưa có baseline runtime để nghiệm thu. RetryStartInput không tự gọi lại SetupInputComponent để hot-rebind defaults lỗi. Sau khi đã sửa cấu hình, dùng phiên mới như hướng dẫn thay vì retry vô hạn hoặc chuyển kiểu ngầm.

**Ngoại lệ khi đang mở:** sample Pan/Dial bị từ chối phải zero đúng rate cũ; không xóa offset, yaw hay Accepted để che lỗi. Stop giữa lần Confirm chỉ ClearVolatile và gỡ context do mình cài: kết quả tích lũy vẫn còn trong model đóng. RetryStartInput hợp lệ lại Reset model thành lượt mới. Hai ranh giới này khác nhau; yêu cầu giữ tiến độ qua mở lại cần thiết kế reset khác và oracle riêng. Tất cả nhánh trên là hợp đồng đọc từ source, chưa có bằng chứng runtime.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Cách xử lý cụ thể |
| --- | --- | --- |
| Giữ đủ E mà count tăng hàng chục | Gắn nghiệp vụ trực tiếp vào mọi Triggered của Hold lặp | Giữ một latch theo lần thử; đối chiếu callbacks với Accepted riêng |
| Thả sớm vẫn nhận | Cộng ở Started, chưa chờ điều kiện | Chỉ nhận ở Triggered hợp lệ; Started chỉ mở trạng thái tạm |
| Progress đầy nhưng count zero | Progress là trình bày, có thể thiếu Triggered hoặc gate không mở | Xem event/source/setup; không gọi Accept từ Widget để che lỗi |
| Đọc bool false ở Ongoing rồi coi là nhả | Nhầm value truy vấn với tín hiệu phần cứng | Dùng event để biết giai đoạn; chỉ dùng value tác động đúng hợp đồng |
| Đọc FVector2D từ action Dial | Tên/phím bị dùng thay interface Value Type | Kiểm tra defaults và GetValueType; không chuyển kiểu ngầm |
| Dịch nhãn tiếp sau nhả | Field rate cũ chưa được dọn | Zero ở Completed/Canceled và StopInput; kiểm tra cả đường đóng |
| Đóng panel mà vẫn giữ trạng thái “đang giữ E” | Chờ end event không được bảo đảm ở mọi ranh giới | ClearVolatile trực tiếp khi đóng quyền nhận |
| Trả count về cũ ở Completed | Đánh đồng dọn indicator với undo kết quả | Count giữ; chỉ holding/progress/latch được kết thúc |
| Trục nhanh gấp đôi ở máy FPS cao | Cộng displacement cố định trong mỗi callback | Với rate của bài, tích phân một lần theo DeltaSeconds |
| Thay mouse delta vào rồi cảm giác sai | Đơn vị bị thay nhưng công thức giữ nguyên | Định nghĩa lại action là rate hay delta trước khi chỉnh sensitivity |
| W/S không triệt tiêu như mong đợi | Giả định quy tắc tổng hợp nhiều mapping chưa được khai báo | Ghi Accumulation Behavior và sample thực; không sửa model từ phỏng đoán |
| Menu mất phím sau đóng bàn | ClearAllMappings xóa phần của chủ khác | Chỉ remove context riêng do fixture cài |
| Context đã thêm nhưng không có callback | Sai input mode/focus/component/binding hoặc mappings | Kiểm tra từng tầng, không coi AddMappingContext trả về là bằng chứng đã nhận |
| Mở lại lúc E vẫn giữ tạo kết quả bất ngờ | Không có policy rebuild/nhả phím rõ ràng | Kiểm chứng options và yêu cầu nhả rồi nhấn mới theo ca riêng |
| Đổi sang one-shot rồi test cuối thao tác lệch | Event lifecycle phụ thuộc trigger cấu hình | Lập oracle mới; không gán Completed bằng “key up” tổng quát |
| Gọi model Accept trực tiếp rồi báo input PASS | Harness bỏ qua toàn bộ engine input | Ghi đúng mức bằng chứng và chạy ca tích hợp riêng |

## 11. Bài thực hành độc lập

### Bài 1. Kiểu và điểm đọc

Một công cụ mới có ba action: `IA_ShelfSpeed` Axis1D, `IA_LabelCursor` Axis2D và `IA_MarkVisit` Boolean với Hold. Hãy:

1. Chọn getter cho từng action.
2. Nêu hai kiểm tra cần có trước khi đọc giá trị tác động.
3. Giải thích vì sao value zero ở Ongoing của MarkVisit chưa chứng minh người dùng đã nhả.
4. Chỉ ra lớp nào nên xử lý cấu hình sai: Widget, adapter hay model.

### Bài 2. Tích phân có đơn vị

Dùng model của bài, ca mới từ zero:

1. SetPan=(0.6,0.8), SetDial=-0.5, Step(2.0).
2. Sau đó zero cả hai input, Step(1.0).
3. Tính offset và yaw sau mỗi bước.
4. Nếu đoạn đầu thay bằng mouse delta mà vẫn dùng công thức này, bạn còn kết luận cùng kết quả nghiệp vụ được không?

Vector (0.6,0.8) đã có độ dài 1. Đừng chuẩn hóa từng thành phần độc lập.

### Bài 3. Một lần giữ, nhiều callback

Model mới nhận chuỗi:

```text
BeginAttempt
UpdateProgress(0.25)
Accept(true)
Accept(true)
Accept(true)
FinishAttempt(false)
BeginAttempt
UpdateProgress(0.15)
FinishAttempt(true)
```

Hãy nêu các bool của ba lần Accept, count Accepted/Canceled cuối cùng, holding/progress cuối cùng. Đây có phải bằng chứng Hold của engine đã chạy đúng 0,6 giây không? Vì sao?

### Bài 4. Dọn mà không giả event

Một bàn đang có Offset=(0.4,0), Yaw=20, Accepted=2, PanInput=(1,0), holding=true. Người dùng mở modal và ứng dụng gọi StopInput trước khi có end event.

1. Những field model nào phải dọn?
2. Offset, Yaw, Accepted có cần trở về zero không?
3. Có nên tự gọi OnConfirmCanceled bằng một instance giả để tăng counter?
4. Khi mở lại bằng RetryStartInput, ca mới bắt đầu bằng dữ kiện gì?

### Bài 5. Sửa một đề xuất sai

Một đồng nghiệp muốn:

- Đọc `Get<bool>()` trong mọi callback và dùng false để reset toàn bộ model.
- Bỏ latch vì “Hold chỉ trigger một lần”.
- Đưa ApplyPan vào cả Triggered lẫn Widget Tick.
- Khi lỗi phím, dùng ClearAllMappings rồi Add lại context.

Nêu rủi ro cụ thể của từng thay đổi và một lựa chọn thay thế giữ được hợp đồng bàn đọc. Không chỉ trả lời “không nên”.

### Bài 6. Phân loại chứng cứ

Một báo cáo ghi:

- Build của năm tệp chưa chạy.
- Harness native M06 đã được người thực hành chạy và ghi Accepted=1.
- Editor hiển thị Hold 0,6 giây, Is One Shot=false.
- Chưa ghi callback engine nào.
- Người viết kết luận “I04 và I05 PASS trên packaged Windows”.

Hãy giữ kết luận nào, bác kết luận nào, và liệt kê tối thiểu ba bằng chứng còn thiếu để nhận phần tích hợp. Không suy rằng ảnh asset đã chứng minh binary packaged chứa cùng cấu hình.

## 12. Câu hỏi tự kiểm tra

1. Value Type có được quyết định chỉ từ tên phím đang dùng không?
2. Started và Triggered có thể cùng frame không; vì sao code không nên đợi ít nhất một frame giữa hai pin?
3. Ongoing có đồng nghĩa trục đang mang giá trị khác zero cho nghiệp vụ không?
4. Trong cấu hình Hold lặp của bài, vì sao TriggeredCallbacks có thể lớn hơn Accepted?
5. Completed có phải một lệnh hoàn tác kết quả Confirm đã nhận không?
6. Nếu một sample Pan sai kiểu bị từ chối, vì sao chỉ return mà không zero field cũ có thể chưa đủ?
7. Hai phép clamp vector input và offset bảo vệ hai điều gì khác nhau?
8. StopInput có cần đợi một Completed/Canceled trước khi dọn state ứng dụng không?
9. Tại sao chỉ gỡ đúng Mapping Context riêng và lưu đúng subsystem của lần cài?
10. Một harness gọi Accept(true) có thể chứng minh điều gì và không thể chứng minh điều gì?

## 13. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** ShelfSpeed đọc float, LabelCursor đọc FVector2D, MarkVisit đọc bool ở nhánh tác động phù hợp. Adapter kiểm tra đúng source action, đúng event và Value Type trước getter; kiểm tra giá trị hữu hạn trước đưa rate vào model. Với instance API đã nêu, value ngoài Triggered có thể bị trả zero theo hợp đồng truy vấn, không là một phép đọc phím vật lý. Adapter chịu trách nhiệm ngăn dữ liệu sai interface; Widget không tự sửa kiểu và model không cast asset.

**Bài 2.** Offset sau bước đầu là (0.6,0.8), vì tốc độ PanRate 0.5 nhân hai giây bằng hệ số 1, chưa chạm biên theo từng thành phần. Yaw=-60 độ, trong miền cho phép. Sau zero input rồi Step(1), cả offset và yaw giữ nguyên. Nếu nguồn trở thành mouse delta, không thể giữ nguyên kết luận ý nghĩa chỉ từ con số: cần xác định đơn vị/chu kỳ của delta và công thức áp dụng, tránh nhân thời gian hai lần.

**Bài 3.** Ba bool là true, false, false. Cuối cùng Accepted=1, Canceled=1, holding=false, progress=0. Latch nhận lần đầu và chặn hai lần tiếp trong cùng attempt. Đây chỉ là kiểm tra model với chuỗi lời gọi, không có action asset, trigger evaluation hoặc callback engine nên không chứng minh ngưỡng thời gian.

**Bài 4.** ClearVolatile đưa PanInput/DialInput về zero, holding=false, latch=false và progress=0. Offset=0.4/0, yaw=20 và Accepted=2 được giữ khi Stop, vì đó là dữ liệu đã tích lũy trong lượt. Không giả một Canceled của engine để làm counter có vẻ đầy đủ; nếu cần thống kê đóng bởi modal, thêm một nguyên nhân nghiệp vụ riêng. RetryStartInput mở lượt model mới bằng Reset nên các giá trị tích lũy trở về zero theo hợp đồng hiện tại, không giữ tiến độ qua lần mở.

**Bài 5.** Bool ở end/chờ không đại diện đầy đủ cho phím; reset toàn model sẽ xóa kết quả đã nhận và các trục khác. Giữ các handler có nghĩa và chỉ đọc value tác động đúng kiểu. Hold có thể lặp theo cấu hình; giữ latch. Hai nơi tích phân tạo thay đổi gấp đôi hoặc phụ thuộc lịch Widget; chỉ Tick model sở hữu công thức. ClearAllMappings can thiệp input của chủ khác; dùng context riêng, tìm lỗi từng tầng và chỉ remove phần mình đã cài.

**Bài 6.** Có thể nhận bằng chứng harness M06 trong môi trường và mã mà người chạy đã ghi; ảnh cấu hình chỉ chứng minh thiết lập đang thấy trong editor. Chưa có căn cứ nhận I04/I05 hoặc packaged Windows. Cần ít nhất build/UHT của đúng source, bản packaged mới cùng cấu hình/nội dung, trace source/event/count ở lượt giữ thực và release, cùng engine/build/map/controller và điều kiện local player/focus. Những cổng chưa thực hiện giữ NOT RUN.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Action asset khai báo Value Type; mapping/modifier chuyển tín hiệu thiết bị tới interface ấy.
2. Có. Một cấu hình đạt điều kiện ngay có thể bắt đầu và trigger trong cùng frame. Started chuẩn bị state; Triggered kiểm tra latch, không cần delay nhân tạo.
3. Không. Đó là giai đoạn đánh giá điều kiện. Cách GetValue công bố dữ liệu còn phụ thuộc event và API đang dùng.
4. Hold được cấu hình lặp khi còn đạt, còn Accepted là kết quả chống nhận trùng theo attempt.
5. Không. Nó kết thúc trạng thái tạm của quá trình input, không tự đổi lịch sử nghiệp vụ.
6. Vì model còn lưu rate hợp lệ từ lần trước. Return không thay field ấy, nên Tick có thể tiếp tục tích phân dữ kiện lỗi thời.
7. Clamp input giới hạn độ lớn tốc độ chuẩn hóa; clamp offset giới hạn vùng điểm chọn được phép tới.
8. Không. Ứng dụng đóng gate và tự dọn phần mình sở hữu. End event có thể không tới theo giả định ở một ranh giới cấu hình/lifecycle khác.
9. Để không xóa cấu hình người chơi/chủ khác và không dọn nhầm một local player mới hoặc một world context khác.
10. Nó chứng minh chính sách latch/count của model với đầu vào đó. Nó không chứng minh mapping, thiết bị, trigger thời gian, callback hay packaged runtime.

</details>

## 14. Checklist nghiệm thu và áp dụng

- [ ] Xác nhận Value Type của cả ba action và ba field không trỏ cùng asset.
- [ ] Chỉ ra source/event/type gate trước từng getter tác động.
- [ ] Giải thích được vì sao log value zero ở event chờ/kết thúc không là raw key state.
- [ ] Đối chiếu riêng Started, giữ chưa đủ, đạt điều kiện, lặp Triggered và kết thúc.
- [ ] Giữ count Accepted độc lập số callback và chứng minh latch theo attempt.
- [ ] Dùng một nơi tích phân rate; không cộng từ Widget hoặc một handler thứ hai.
- [ ] Phân biệt rate của bàn phím/cần gạt với mouse delta trước khi đổi mapping.
- [ ] Zero input trên cả đường end thông thường và đường Stop của ứng dụng.
- [ ] Dọn đúng context riêng trên đúng subsystem, không ClearAllMappings.
- [ ] Giữ baseline một local player Standalone và thả phím trước khi mở.
- [ ] Ghi riêng ca sửa trigger one-shot, không bê nguyên oracle của Hold lặp.
- [ ] Tách harness model khỏi chứng cứ input engine và bản packaged.
- [ ] Giữ NOT RUN cho build/runtime chưa thực hiện; ghi lỗi đầu tiên và bước đầu lệch.
- [ ] Không chuyển cleanup indicator thành undo kết quả đã commit.

**Điểm mang theo:** Hãy đọc value theo đúng interface, đọc event theo đúng cấu hình trigger và áp dụng nghiệp vụ qua một cổng riêng. Khi ba tầng ấy tách rời, một phím “không nhận” có thể được điều tra bằng dữ kiện thay vì sửa đồng thời mapping, UI và logic.

## 15. Tài liệu tham khảo chính thức

- [Enhanced Input, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): action, modifier, trigger, mapping.
- [FInputActionValue, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/FInputActionValue?application_version=5.5): kiểu và getter.
- [FInputActionInstance, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/FInputActionInstance?application_version=5.5): value/event/thời gian.
- [TriggerEvent, Epic 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/TriggerEvent?application_version=5.5): ý nghĩa chuyển trạng thái; bài không chạy Python.
- [UInputTriggerHold, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerHold?application_version=5.5): threshold và one-shot.
- [BindAction, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/BindAction?application_version=5.5): instance handler.
- [UInputAction, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UInputAction?application_version=5.5): ValueType và cấu hình action.
- [AddMappingContext, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5): request context.
- [FModifyContextOptions, API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions): trang hiện hiển thị UE 5.9; rà header của target.

Fixture, model, oracle và bài tập là thiết kế học tập; các link không chứng minh năm tệp đã build hoặc mọi nền tảng có cùng trace. API ghim 5.5 cần đối chiếu khi tích hợp vào target 5.6.
