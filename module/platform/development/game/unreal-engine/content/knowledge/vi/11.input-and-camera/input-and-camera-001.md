# Tạo Input Action và Input Mapping Context với Enhanced Input

> **Trọng tâm bài học:** Phím W không mang sẵn ý nghĩa “đi lên bản đồ” hay “cuộn thẻ hiện vật”. **Nguyên tắc cốt lõi:** Hãy mô tả ý định bằng Input Action, ghép thiết bị với ý định bằng Input Mapping Context, rồi chỉ cài các context thuộc đúng người chơi và đúng chế độ của giao diện.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Tạo Input Action kiểu Boolean, Axis1D và Axis2D theo dữ liệu mà hàm xử lý thật sự cần.
2. Tạo ba Input Mapping Context có trách nhiệm tách biệt, đặt mapping và modifier ở đúng tầng.
3. Giải thích sự khác nhau giữa asset đã tồn tại, action đã bind và context đã được yêu cầu áp dụng cho LocalPlayer.
4. Cài, bổ sung và gỡ context do mình quản lý mà không xóa context của tính năng khác.
5. Lập ca đối chiếu cho trục bị đảo, context sai người, phím đang giữ khi đổi chế độ và đăng ký bị lặp.
6. Tách bằng chứng đầu vào, trạng thái ứng dụng và hình ảnh UI khi nghiệm thu một ca Enhanced Input.

## 1. Bối cảnh và phạm vi

Trong chương **Input và camera** của module Unreal Engine với Blueprint và C++, bài này xây dựng một phòng đọc của bảo tàng ảo. Người xem dùng WASD để dịch con trỏ trên bản đồ số, mở thẻ thông tin bằng Tab và dùng W/S để cuộn thẻ. Một phím E có hai ý nghĩa theo chế độ, nhưng không được đồng thời xác nhận bản đồ và đánh dấu thẻ.

**Phạm vi kỹ thuật:** Fixture được thiết kế cho project C++ Unreal Engine 5.6, Windows, một LocalPlayer ở Standalone. Các tên asset, module, dữ kiện và mã bảo tàng bên dưới là thiết kế học tập của bài, không phải một sample đã được chạy. Không có tuyên bố mã đã build, qua UHT, chạy PIE hoặc đóng gói thành công. Các bảng kết quả là oracle cần kiểm chứng.

Mẫu không triển khai remap lưu theo tài khoản, gamepad, touch, CommonUI, multiplayer hay điều khiển nhân vật. Con trỏ bản đồ là một giá trị hai chiều trong miền `[-1,1]`, không phải vị trí vật lý của Pawn. Camera đứng yên giúp tách một lỗi input khỏi một lỗi CharacterMovement.

## 2. Ý định, mapping và bên xử lý

Một lần nhấn D đi qua các tầng khác nhau: thiết bị phát tín hiệu, mapping tạo giá trị, action đánh giá ý định, rồi ứng dụng quyết định có được sửa state hay không.

Input Action mô tả ý định, không phải alias của phím. Các thuộc tính kiểu giá trị, consume và trigger có trong [UInputAction, API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputAction?application_version=5.5). IA_MapPan có thể được gắn với thiết bị khác mà không đổi nghĩa; IA_MapSelect và IA_CardMark khác nghĩa dù cùng dùng E.

Context là asset tập hợp mapping theo tình huống, không tự thay biến chế độ của ứng dụng. [UInputMappingContext, API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputMappingContext?application_version=5.5)

Ba việc phải tách riêng:

- Tạo IA: có tài sản mô tả ý định.
- Bind IA: có hàm nghe đúng sự kiện.
- Cài IMC vào subsystem của LocalPlayer: có nhóm mapping áp dụng cho đúng người.

Thiếu một tầng thì không thêm tuyến WASD legacy vào Level Blueprint để che lỗi.

| Ý định | Value Type | Dữ liệu cần đọc |
| --- | --- | --- |
| Dịch bản đồ | Axis2D | FVector2D có hai thành phần |
| Cuộn thẻ | Axis1D | Float có dấu |
| Xác nhận bản đồ, đánh dấu thẻ, toggle, snapshot | Boolean | Sự kiện một lần theo trigger đã cấu hình |

Mã xác minh loại asset, nhưng không tự xác nhận toàn bộ mapping trong editor. Tên biến X/Y không sửa được một Value Type sai.

## 3. Đặc tả GalleryInputLab

### 3.1. Hành vi cần có

Browse dùng WASD dịch Cursor và E tăng Select; Card dùng W/S đổi Scroll và E tăng Mark, không đổi Cursor. Tab đổi chế độ; P in snapshot. Đổi chế độ giữ dữ liệu tích lũy. EndPlay thu hồi quyền nhập và dọn context sở hữu.

Dữ kiện ban đầu:

```text
Ready = false cho tới khi bộ điều phối yêu cầu cài context
Card = false
Cursor = (0.000, 0.000)
Scroll = 0.500
Select = 0
Mark = 0
Map speed = 0.5 đơn vị bản đồ / giây được tích phân
Card scroll speed = 0.25 đơn vị / giây được tích phân
```

Mỗi bước tích phân dùng `min(DeltaSeconds, 0.1)` và không nhận DeltaSeconds âm. Giới hạn này là chính sách học tập để một hitch lớn không làm con trỏ nhảy quá xa, không phải khẳng định về hiệu năng hoặc một bộ sửa frame rate. Vì có giới hạn ấy, không dùng wall-clock hai giây trong một phiên bị đứng hình làm oracle tọa độ chính xác.

Các counter được chặn ở 1.000.000 để không dùng overflow làm trạng thái của ví dụ. Counter tăng một lần cho một sự kiện được chấp nhận, không là số lần một phím vật lý đã xuống ở mọi hoàn cảnh của hệ điều hành.

### 3.2. Ba context và quyền quản lý

| Context | Priority khi cài | Có mặt khi Browse | Có mặt khi Card | Chủ duy nhất trong fixture |
| --- | ---: | --- | --- | --- |
| IMC_GallerySystem | 100 | Có | Có | Controller của LocalPlayer hiện tại |
| IMC_GalleryBrowse | 0 | Có | Có | Cùng Controller |
| IMC_GalleryCard | 50 | Không | Có | Cùng Controller |

Priority là giá trị khi áp dụng context cho player, không phải mặc định được suy từ tên IMC. Epic mô tả mapping ưu tiên cao được xét trước và có thể chặn mapping thấp hơn nếu consume input. [AddMappingContext, API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5)

Trong Card, W/S/E bị nhóm Card cạnh tranh trực tiếp với nhóm Browse. A/D không có mapping trong Card nên priority không tự biến chúng thành “không tồn tại”; guard `bCardOpen` mới bảo đảm chúng không sửa bản đồ. Đây là ca cố ý để người học thấy ưu tiên không đồng nghĩa một modal tự khóa mọi thao tác.

Không đặt hai context cùng priority rồi phụ thuộc vào thứ tự editor hiển thị. Không dùng cùng một IMC của fixture từ một tính năng khác: ví dụ này yêu cầu sở hữu độc quyền ba asset context ấy trong phạm vi LocalPlayer. Nếu đã thấy một trong chúng được áp dụng, quá trình kích hoạt từ chối thay vì xóa của người khác.

### 3.3. Sản phẩm bàn giao

Cần đủ sáu IA, ba IMC, sáu tệp C++, Blueprint Controller đã gán asset, Blueprint mode và map thử. Phiếu nghiệm thu ghi riêng mapping/input với kết quả state. Widget nếu có chỉ đọc, không thêm một tuyến input khác.

Cursor đứng yên có thể do guard; muốn chứng minh priority còn cần debug action/context. Không lấy một ảnh cuối thay mọi loại bằng chứng.

## 4. Tạo sáu Input Action

Tạo thư mục `/Game/GalleryInput/Input`. Trong Content Browser, dùng mục Input để tạo asset; tên menu phụ có thể thay đổi theo bản editor, nhưng loại asset phải là Input Action hoặc Input Mapping Context thật, không phải Blueprint đặt tên giống.

Theo hướng dẫn Enhanced Input của Epic, action, mapping, modifier và trigger là các khái niệm tách biệt, còn mapping context được đưa tới subsystem của từng LocalPlayer. [Enhanced Input, hướng dẫn Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6)

Thiết lập:

| Asset | Value Type | Triggers ở action | Modifiers ở action |
| --- | --- | --- | --- |
| IA_MapPan | Axis2D | Rỗng | Rỗng |
| IA_MapSelect | Digital/Boolean | Một Pressed | Rỗng |
| IA_CardScroll | Axis1D | Rỗng | Rỗng |
| IA_CardMark | Digital/Boolean | Một Pressed | Rỗng |
| IA_ToggleCard | Digital/Boolean | Một Pressed | Rỗng |
| IA_Snapshot | Digital/Boolean | Một Pressed | Rỗng |

Với cả sáu asset, bật Consume Input, không bật Reserve All Mappings và không bật Trigger When Paused. Không thêm trigger ở cấp mapping trong baseline. Các thiết lập ấy được ghi thành một phần đặc tả; mã không tự sửa asset để “hợp thức hóa” cấu hình khác.

`Pressed` phát một lần khi input vượt ngưỡng tác động, không phát lặp chỉ vì vẫn giữ input. Vì vậy mẫu bind sự kiện Triggered của bốn Boolean action đã có Pressed, thay vì dùng Triggered của một action không có trigger rồi mong nó tự thành một lần nhấn. [UInputTriggerPressed, API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerPressed?application_version=5.5)

Không suy ra Started đồng nghĩa “hành động đã được chấp nhận” cho mọi trigger. Nếu đổi IA_CardMark sang Hold, hợp đồng đánh dấu và ca giữ/thả sớm phải được thiết kế lại. Bài hiện tại chỉ cấu hình Pressed; nó không dạy lẫn một nút bấm đơn với một chuỗi hold hoàn chỉnh.

**Điểm kiểm tra trước khi đi tiếp:** Mở từng asset thật, đọc Value Type và danh sách Triggers; không chỉ nhìn icon hoặc tên. Lưu tất cả. Nếu vừa đổi kiểu sau khi tạo node Blueprint, biên dịch lại Blueprint liên quan và kiểm tra kiểu chân dữ liệu.

## 5. Tạo ba Input Mapping Context

### 5.1. IMC_GallerySystem

| Action | Phím | Modifier của mapping | Trigger của mapping |
| --- | --- | --- | --- |
| IA_ToggleCard | Tab | Không | Không |
| IA_Snapshot | P | Không | Không |

Hai action này không xuất hiện ở Browse hoặc Card. Tách chúng giữ lối ra khỏi Card ngay cả khi Card đang giành W/S/E. Không cần tăng priority lên một số cực lớn; 100 chỉ có ý nghĩa so với 50 và 0 trong fixture đã biết.

### 5.2. IMC_GalleryBrowse

| Action | Phím | Danh sách modifier theo thứ tự |
| --- | --- | --- |
| IA_MapPan | D | Rỗng |
| IA_MapPan | A | Negate |
| IA_MapPan | W | Swizzle Input Axis Values, Order = YXZ |
| IA_MapPan | S | Negate, sau đó Swizzle Input Axis Values, Order = YXZ |
| IA_MapSelect | E | Rỗng |

Phím số hóa một chiều được đưa sang thành phần cần dùng của action hai chiều. Swizzle là thao tác đổi vị trí thành phần, không phải nhân tốc độ. API công bố trường Order và mục đích chuyển đầu vào một chiều sang trục Y. [UInputModifierSwizzleAxis, API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierSwizzleAxis?application_version=5.5)

Trong cấu hình này, khi chỉ giữ một phím:

```text
D -> (+1,  0)
A -> (-1,  0)
W -> ( 0, +1)
S -> ( 0, -1)
```

Trên mapping S, chọn Negate cho các trục phù hợp trước bước swizzle; với raw bàn phím đang nằm ở X, cần làm X âm rồi đổi X sang Y. Không vừa negate ở mapping vừa thêm negate toàn action, vì hai lần đảo sẽ làm một số dấu quay lại như cũ.

Mẫu không dùng cặp phím đối nghịch W/S hay A/D đồng thời làm oracle. Khi mở rộng, phải chốt Accumulation Behavior của action, thiết bị và cách ghép giá trị, thay vì mặc định rằng mọi cấu hình engine đều cộng/trừ giống một vector giấy. Kiểu Axis2D tự nó chưa cam kết chính sách xung đột nhiều mapping.

### 5.3. IMC_GalleryCard

| Action | Phím | Modifier |
| --- | --- | --- |
| IA_CardScroll | W | Không |
| IA_CardScroll | S | Negate |
| IA_CardMark | E | Không |

Ở đây W vẫn nằm trên X của một giá trị một chiều; không thêm Swizzle YXZ. Mã đọc float, không đọc Y. Một người copy modifier W từ MapPan sang CardScroll sẽ tạo một cấu hình không khớp ý định của hợp đồng này.

Giữ Triggers ở mapping rỗng. Pressed đã đặt ở IA_CardMark. Nếu thêm một trigger nữa mà không ghi lại, bạn không còn đang chạy baseline của bài.

### 5.4. Rà trước khi viết mã

Lưu đủ chín asset; đối chiếu path, Value Type, trigger và modifier. Không có tuyến legacy sửa Cursor, không gán nhầm hai trường tới một asset. Baseline không dùng chord, dead zone, response curve hoặc remap preset; thay đổi chúng cần ca riêng.

## 6. Chuẩn bị module và hợp đồng của mã C++

Dùng project C++ tên `GalleryInputLab`. Các tệp dưới đây dùng macro `GALLERYINPUTLAB_API`; đổi macro theo tên module thực tế của bạn, không đổi rời rạc tên lớp và generated header.

Bổ sung dependency vào constructor Build.cs hiện có, không thay toàn bộ file do template sinh:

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

Bật Enhanced Input plugin nếu project của bạn chưa bật; trong Project Settings → Input, kiểm tra Default Player Input Class là EnhancedPlayerInput và Default Input Component Class là EnhancedInputComponent. Ghi lại lớp thực tế khi chẩn đoán, vì template hoặc project cũ có thể khác.

Danh mục sáu tệp:

```text
CatalogInputController.h
CatalogInputController.cpp
CatalogCameraPawn.h
CatalogCameraPawn.cpp
CatalogInputGameMode.h
CatalogInputGameMode.cpp
```

Mã chỉ làm việc trên game thread ở Standalone. Controller là nơi bind, cài và gỡ context. Pawn không bind thêm action. Đây là lựa chọn của fixture, không phải quy tắc mọi game đều phải bind trong PlayerController.

Hai mốc SetupInputComponent và BeginPlay đều gọi `TryActivate`. Hàm này chỉ đi tiếp khi cả binding lẫn điều kiện BeginPlay đã có. Thiết kế không cần giả một thứ tự gọi tùy ý để giải thích vì sao subsystem “chắc chắn sẵn”. Nếu một điều kiện không có, ca dừng với log, không thêm Delay đoán mò.

Các binding có handle riêng. Khi cần setup lại, chỉ những handle do Controller này tạo được gỡ; không xóa mọi binding của component. API Epic công bố `RemoveBindingByHandle` và kiểu handle `uint32`. Trang API được tra hiện hiển thị nhánh 5.8; đối chiếu header của engine 5.6 thực tế trước khi build, không coi liên kết là bằng chứng đã compile mẫu. [RemoveBindingByHandle, API Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/RemoveBindingByHandle)

## 7. Sản phẩm mẫu: bộ điều phối input của phòng đọc triển lãm

### 7.1. CatalogInputController.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerController.h"
#include "InputActionValue.h"
#include "CatalogInputController.generated.h"

class UEnhancedInputComponent;
class UEnhancedInputLocalPlayerSubsystem;
class UInputAction;
class UInputMappingContext;

UCLASS()
class GALLERYINPUTLAB_API ACatalogInputController
    : public APlayerController
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintPure, Category = "Gallery Input")
    FString ReadState() const;

protected:
    virtual void BeginPlay() override;
    virtual void SetupInputComponent() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Contexts")
    TObjectPtr<UInputMappingContext> SystemContext;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Contexts")
    TObjectPtr<UInputMappingContext> BrowseContext;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Contexts")
    TObjectPtr<UInputMappingContext> CardContext;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> MapPanAction;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> MapSelectAction;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> CardScrollAction;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> CardMarkAction;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> ToggleCardAction;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery Input|Actions")
    TObjectPtr<UInputAction> SnapshotAction;

private:
    bool ValidateAssets(FString& OutReason) const;
    bool CanHandleInput() const;
    void TryActivate();
    void StopOwnedInput();
    void RemoveOwnedBindings();
    void PrintState(const TCHAR* Reason) const;

    void OnMapPan(const FInputActionValue& Value);
    void OnMapPanEnd(const FInputActionValue& Value);
    void OnMapSelect(const FInputActionValue& Value);
    void OnCardScroll(const FInputActionValue& Value);
    void OnCardScrollEnd(const FInputActionValue& Value);
    void OnCardMark(const FInputActionValue& Value);
    void OnToggleCard(const FInputActionValue& Value);
    void OnSnapshot(const FInputActionValue& Value);

    static void IncrementBounded(int32& Counter);

    TWeakObjectPtr<UEnhancedInputComponent> BoundInput;
    TWeakObjectPtr<UEnhancedInputLocalPlayerSubsystem> AppliedSubsystem;
    TArray<uint32> OwnedBindingHandles;

    bool bBeginPlayReached = false;
    bool bBindingsReady = false;
    bool bReady = false;
    bool bEnding = false;
    bool bOwnsContextRequests = false;
    bool bCardOpen = false;

    FVector2D Cursor = FVector2D::ZeroVector;
    FVector2D LastMapValue = FVector2D::ZeroVector;
    float Scroll = 0.5f;
    float LastScrollValue = 0.0f;

    int32 SelectCount = 0;
    int32 MarkCount = 0;
    int32 RawMapCallbacks = 0;
    int32 RawScrollCallbacks = 0;
};
```

### 7.2. CatalogInputController.cpp: xác minh và binding

```cpp
#include "CatalogInputController.h"

#include "EnhancedInputComponent.h"
#include "EnhancedInputSubsystems.h"
#include "EnhancedInputSubsystemInterface.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "InputAction.h"
#include "InputMappingContext.h"

void ACatalogInputController::IncrementBounded(int32& Counter)
{
    if (Counter < 1000000)
    {
        ++Counter;
    }
}

bool ACatalogInputController::ValidateAssets(
    FString& OutReason) const
{
    OutReason.Reset();

    if (!IsValid(SystemContext)
        || !IsValid(BrowseContext)
        || !IsValid(CardContext))
    {
        OutReason = TEXT("MISSING_CONTEXT");
        return false;
    }

    if (SystemContext == BrowseContext
        || SystemContext == CardContext
        || BrowseContext == CardContext)
    {
        OutReason = TEXT("CONTEXTS_MUST_BE_DISTINCT");
        return false;
    }

    const UInputAction* Actions[] =
    {
        MapPanAction.Get(),
        MapSelectAction.Get(),
        CardScrollAction.Get(),
        CardMarkAction.Get(),
        ToggleCardAction.Get(),
        SnapshotAction.Get()
    };

    const EInputActionValueType Types[] =
    {
        EInputActionValueType::Axis2D,
        EInputActionValueType::Boolean,
        EInputActionValueType::Axis1D,
        EInputActionValueType::Boolean,
        EInputActionValueType::Boolean,
        EInputActionValueType::Boolean
    };

    TSet<const UInputAction*> Seen;

    for (int32 Index = 0; Index < 6; ++Index)
    {
        const UInputAction* Action = Actions[Index];

        if (!IsValid(Action))
        {
            OutReason = FString::Printf(
                TEXT("MISSING_ACTION_%d"), Index);
            return false;
        }

        if (Seen.Contains(Action))
        {
            OutReason = TEXT("ACTIONS_MUST_BE_DISTINCT");
            return false;
        }

        if (Action->ValueType != Types[Index])
        {
            OutReason = FString::Printf(
                TEXT("WRONG_ACTION_TYPE_%d"), Index);
            return false;
        }

        Seen.Add(Action);
    }

    return true;
}

void ACatalogInputController::BeginPlay()
{
    Super::BeginPlay();
    bBeginPlayReached = true;
    TryActivate();
}

void ACatalogInputController::SetupInputComponent()
{
    Super::SetupInputComponent();

    // Deactivate requests as well if this component is set up again.
    StopOwnedInput();

    UEnhancedInputComponent* Enhanced =
        Cast<UEnhancedInputComponent>(InputComponent);

    FString Reason;
    if (!IsValid(Enhanced) || !ValidateAssets(Reason))
    {
        UE_LOG(
            LogTemp, Warning,
            TEXT("[GalleryInput] binding rejected: %s"),
            IsValid(Enhanced)
                ? *Reason
                : TEXT("NOT_ENHANCED_INPUT_COMPONENT"));
        return;
    }

    BoundInput = Enhanced;

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            MapPanAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnMapPan).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            MapPanAction.Get(), ETriggerEvent::Completed,
            this, &ThisClass::OnMapPanEnd).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            MapPanAction.Get(), ETriggerEvent::Canceled,
            this, &ThisClass::OnMapPanEnd).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            MapSelectAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnMapSelect).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            CardScrollAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnCardScroll).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            CardScrollAction.Get(), ETriggerEvent::Completed,
            this, &ThisClass::OnCardScrollEnd).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            CardScrollAction.Get(), ETriggerEvent::Canceled,
            this, &ThisClass::OnCardScrollEnd).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            CardMarkAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnCardMark).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            ToggleCardAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnToggleCard).GetHandle());

    OwnedBindingHandles.Add(
        Enhanced->BindAction(
            SnapshotAction.Get(), ETriggerEvent::Triggered,
            this, &ThisClass::OnSnapshot).GetHandle());

    bBindingsReady = true;
    TryActivate();
}

bool ACatalogInputController::CanHandleInput() const
{
    const UWorld* World = GetWorld();

    return bReady
        && !bEnding
        && IsLocalController()
        && IsValid(World)
        && World->GetNetMode() == NM_Standalone
        && AppliedSubsystem.IsValid();
}

void ACatalogInputController::TryActivate()
{
    if (bEnding || bReady
        || !bBeginPlayReached || !bBindingsReady)
    {
        return;
    }

    UWorld* World = GetWorld();
    ULocalPlayer* Local = GetLocalPlayer();

    if (!IsLocalController()
        || !IsValid(World)
        || World->GetNetMode() != NM_Standalone
        || !IsValid(Local))
    {
        UE_LOG(
            LogTemp, Warning,
            TEXT("[GalleryInput] activation rejected: LOCAL_STANDALONE_REQUIRED"));
        return;
    }

    UEnhancedInputLocalPlayerSubsystem* Subsystem =
        ULocalPlayer::GetSubsystem<
            UEnhancedInputLocalPlayerSubsystem>(Local);

    if (!IsValid(Subsystem))
    {
        UE_LOG(
            LogTemp, Warning,
            TEXT("[GalleryInput] activation rejected: NO_SUBSYSTEM"));
        return;
    }

    // These three assets are exclusively owned by this fixture.
    if (Subsystem->HasMappingContext(SystemContext.Get())
        || Subsystem->HasMappingContext(BrowseContext.Get())
        || Subsystem->HasMappingContext(CardContext.Get()))
    {
        UE_LOG(
            LogTemp, Warning,
            TEXT("[GalleryInput] activation rejected: CONTEXT_ALREADY_APPLIED"));
        return;
    }

    FModifyContextOptions Options;
    Options.bForceImmediately = false;
    Options.bIgnoreAllPressedKeysUntilRelease = true;
    Options.bNotifyUserSettings = false;

    AppliedSubsystem = Subsystem;
    bOwnsContextRequests = true;
    bCardOpen = false;
    LastMapValue = FVector2D::ZeroVector;
    LastScrollValue = 0.0f;

    // Ready means the fixture issued its requests, not a rebuild certificate.
    bReady = true;

    Subsystem->AddMappingContext(SystemContext.Get(), 100, Options);
    Subsystem->AddMappingContext(BrowseContext.Get(), 0, Options);

    FInputModeGameOnly Mode;
    SetInputMode(Mode);
    bShowMouseCursor = false;

    PrintState(TEXT("CONTEXTS_REQUESTED"));
}
```

`Ready=1` không chứng nhận control mappings đã rebuild ngay trong cùng khung. Mẫu không force rebuild đồng bộ từ callback. API công bố lựa chọn áp dụng ngay hoặc chờ cuối frame, cùng chính sách bỏ qua các phím còn giữ trong lúc rebuild. [FModifyContextOptions, API Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions?application_version=5.5)

Quá trình setup lại ngừng bộ cũ trước khi dựng binding mới. Nó không hứa giữ nguyên chế độ Card qua việc tái tạo input component: TryActivate đưa chế độ về Browse, nhưng các giá trị Cursor/Scroll/counter vẫn thuộc cùng Controller. Hợp đồng này khác mở/đóng thẻ bình thường và phải ghi rõ nếu kiểm tra setup lại.

### 7.3. CatalogInputController.cpp: xử lý ý định và cleanup

Nối tiếp cùng tệp .cpp:

```cpp
void ACatalogInputController::OnMapPan(
    const FInputActionValue& Value)
{
    if (!CanHandleInput())
    {
        return;
    }

    IncrementBounded(RawMapCallbacks);

    if (bCardOpen)
    {
        return;
    }

    FVector2D Axis = Value.Get<FVector2D>();
    if (!FMath::IsFinite(Axis.X) || !FMath::IsFinite(Axis.Y))
    {
        return;
    }

    Axis = Axis.GetClampedToMaxSize(1.0);
    LastMapValue = Axis;

    const double Dt = FMath::Clamp(
        static_cast<double>(GetWorld()->GetDeltaSeconds()),
        0.0, 0.1);

    Cursor.X = FMath::Clamp(
        Cursor.X + Axis.X * 0.5 * Dt, -1.0, 1.0);
    Cursor.Y = FMath::Clamp(
        Cursor.Y + Axis.Y * 0.5 * Dt, -1.0, 1.0);
}

void ACatalogInputController::OnMapPanEnd(
    const FInputActionValue& Value)
{
    LastMapValue = FVector2D::ZeroVector;
}

void ACatalogInputController::OnMapSelect(
    const FInputActionValue& Value)
{
    if (CanHandleInput() && !bCardOpen)
    {
        IncrementBounded(SelectCount);
        PrintState(TEXT("MAP_SELECT"));
    }
}

void ACatalogInputController::OnCardScroll(
    const FInputActionValue& Value)
{
    if (!CanHandleInput())
    {
        return;
    }

    IncrementBounded(RawScrollCallbacks);

    if (!bCardOpen)
    {
        return;
    }

    const float Axis = Value.Get<float>();
    if (!FMath::IsFinite(Axis))
    {
        return;
    }

    LastScrollValue = FMath::Clamp(Axis, -1.0f, 1.0f);
    const float Dt = FMath::Clamp(
        GetWorld()->GetDeltaSeconds(), 0.0f, 0.1f);

    Scroll = FMath::Clamp(
        Scroll + LastScrollValue * 0.25f * Dt,
        0.0f, 1.0f);
}

void ACatalogInputController::OnCardScrollEnd(
    const FInputActionValue& Value)
{
    LastScrollValue = 0.0f;
}

void ACatalogInputController::OnCardMark(
    const FInputActionValue& Value)
{
    if (CanHandleInput() && bCardOpen)
    {
        IncrementBounded(MarkCount);
        PrintState(TEXT("CARD_MARK"));
    }
}

void ACatalogInputController::OnToggleCard(
    const FInputActionValue& Value)
{
    if (!CanHandleInput())
    {
        return;
    }

    UEnhancedInputLocalPlayerSubsystem* Subsystem =
        AppliedSubsystem.Get();

    if (!IsValid(Subsystem))
    {
        return;
    }

    bCardOpen = !bCardOpen;
    LastMapValue = FVector2D::ZeroVector;
    LastScrollValue = 0.0f;

    FModifyContextOptions Options;
    Options.bForceImmediately = false;
    Options.bIgnoreAllPressedKeysUntilRelease = true;
    Options.bNotifyUserSettings = false;

    if (bCardOpen)
    {
        Subsystem->AddMappingContext(CardContext.Get(), 50, Options);
    }
    else
    {
        Subsystem->RemoveMappingContext(CardContext.Get(), Options);
    }

    PrintState(TEXT("MODE_CHANGED_REQUESTED"));
}

void ACatalogInputController::OnSnapshot(
    const FInputActionValue& Value)
{
    if (CanHandleInput())
    {
        PrintState(TEXT("SNAPSHOT"));
    }
}

FString ACatalogInputController::ReadState() const
{
    return FString::Printf(
        TEXT("Ready=%d Card=%d Cursor=(%.3f,%.3f) Scroll=%.3f ")
        TEXT("Select=%d Mark=%d RawMap=%d RawScroll=%d ")
        TEXT("MapValue=(%.3f,%.3f) ScrollValue=%.3f"),
        bReady ? 1 : 0,
        bCardOpen ? 1 : 0,
        Cursor.X, Cursor.Y,
        static_cast<double>(Scroll),
        SelectCount, MarkCount,
        RawMapCallbacks, RawScrollCallbacks,
        LastMapValue.X, LastMapValue.Y,
        static_cast<double>(LastScrollValue));
}

void ACatalogInputController::PrintState(
    const TCHAR* Reason) const
{
    UE_LOG(
        LogTemp, Log,
        TEXT("[GalleryInput] %s %s"),
        Reason, *ReadState());
}

void ACatalogInputController::RemoveOwnedBindings()
{
    if (UEnhancedInputComponent* Enhanced = BoundInput.Get())
    {
        for (const uint32 Handle : OwnedBindingHandles)
        {
            Enhanced->RemoveBindingByHandle(Handle);
        }
    }

    OwnedBindingHandles.Reset();
    BoundInput.Reset();
    bBindingsReady = false;
}

void ACatalogInputController::StopOwnedInput()
{
    // Revoke semantic permission before asking for mapping changes.
    bReady = false;
    bCardOpen = false;
    LastMapValue = FVector2D::ZeroVector;
    LastScrollValue = 0.0f;

    if (bOwnsContextRequests)
    {
        if (UEnhancedInputLocalPlayerSubsystem* Subsystem =
                AppliedSubsystem.Get())
        {
            FModifyContextOptions Options;
            Options.bForceImmediately = false;
            Options.bIgnoreAllPressedKeysUntilRelease = true;
            Options.bNotifyUserSettings = false;

            Subsystem->RemoveMappingContext(CardContext.Get(), Options);
            Subsystem->RemoveMappingContext(BrowseContext.Get(), Options);
            Subsystem->RemoveMappingContext(SystemContext.Get(), Options);
        }
    }

    bOwnsContextRequests = false;
    AppliedSubsystem.Reset();
    RemoveOwnedBindings();
}

void ACatalogInputController::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEnding = true;
    StopOwnedInput();
    Super::EndPlay(EndPlayReason);
}
```

RawMap/RawScroll đếm callback, không đồng nghĩa thao tác được chấp nhận. LastMapValue là hướng, Cursor là kết quả có clamp. Completed/Canceled chỉ xóa mẫu gần nhất, không undo vị trí.

Cleanup tắt bReady trước khi gỡ mapping; không đợi rebuild để thu hồi quyền ứng dụng. Mã không sửa asset runtime: UnmapAll trên asset khác RemoveMappingContext khỏi player.

## 8. Pawn camera và GameMode tối thiểu

### 8.1. CatalogCameraPawn.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "CatalogCameraPawn.generated.h"

class UCameraComponent;
class USceneComponent;

UCLASS()
class GALLERYINPUTLAB_API ACatalogCameraPawn : public APawn
{
    GENERATED_BODY()

public:
    ACatalogCameraPawn();

private:
    UPROPERTY(VisibleAnywhere, Category = "Gallery Camera")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, Category = "Gallery Camera")
    TObjectPtr<UCameraComponent> Camera;
};
```

### 8.2. CatalogCameraPawn.cpp

```cpp
#include "CatalogCameraPawn.h"

#include "Camera/CameraComponent.h"
#include "Components/SceneComponent.h"

ACatalogCameraPawn::ACatalogCameraPawn()
{
    PrimaryActorTick.bCanEverTick = false;
    AutoPossessPlayer = EAutoReceiveInput::Disabled;
    AutoPossessAI = EAutoPossessAI::Disabled;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(
        TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);

    Camera = CreateDefaultSubobject<UCameraComponent>(
        TEXT("Camera"));
    Camera->SetupAttachment(SceneRoot);
    Camera->bUsePawnControlRotation = false;

    bUseControllerRotationPitch = false;
    bUseControllerRotationYaw = false;
    bUseControllerRotationRoll = false;
}
```

### 8.3. CatalogInputGameMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "CatalogInputGameMode.generated.h"

UCLASS()
class GALLERYINPUTLAB_API ACatalogInputGameMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    ACatalogInputGameMode();
};
```

### 8.4. CatalogInputGameMode.cpp

```cpp
#include "CatalogInputGameMode.h"

#include "CatalogCameraPawn.h"
#include "CatalogInputController.h"

ACatalogInputGameMode::ACatalogInputGameMode()
{
    PlayerControllerClass = ACatalogInputController::StaticClass();
    DefaultPawnClass = ACatalogCameraPawn::StaticClass();
}
```

GameMode sẽ được cấu hình dùng Blueprint Controller đã gán asset ở bước sau; lớp native chỉ là default có chủ đích. Nếu chạy ngay native Controller chưa gán gì, log MISSING_CONTEXT là kết quả từ chối setup hợp lệ, không phải bằng chứng plugin hỏng.

Camera không phản hồi WASD, vì WASD ở đây dịch một giá trị bản đồ. Giữ đặc tả ấy khi xem video: Pawn đứng yên là đúng, không phải dấu hiệu thất bại của IA_MapPan.

### 8.5. Bàn giao ca đầu-cuối và nhánh từ chối

Sản phẩm hoàn chỉnh gồm sáu tệp của mục 7–8, dependency mục 6, sáu IA và ba IMC đúng bảng mục 4–5, hai Blueprint cùng map `L_GalleryInput` ở mục 9. Ca B0–B10 nối các artifact ấy thành một vòng sử dụng: từ Browse chọn hai lần, mở Card để cuộn và đánh dấu một lần, rồi đóng Card và chọn thêm một lần. Đầu ra cuối cần đối chiếu là Card=0, Select=3, Mark=1; Cursor/Scroll phải đúng hợp đồng từng bước, không có một tọa độ cố định nếu chưa ghi dt. Đây là bộ source và đặc tả cần tích hợp, không phải binary hoặc asset đã được tạo trong Unreal.

| Quyết định thiết kế | Vì sao chọn trong GalleryInputLab | Đánh đổi cần giữ khi sửa |
| --- | --- | --- |
| Tách action theo ý định và kiểu giá trị | MapPan cần hai chiều, CardScroll cần một chiều; Select và Mark là hai hành vi khác dù cùng phím E | Đổi kiểu hoặc tái dùng một asset phải rà cả getter, binding và ca nghiệm thu, không chỉ đổi nhãn |
| System tồn tại suốt hai chế độ, Card chồng trên Browse | Tab còn lối ra, còn W/S/E có cạnh tranh cụ thể để khảo sát priority | A/D không bị context Card che; vẫn phải có guard nghiệp vụ và chứng cứ input riêng |
| Controller quản lý cả binding lẫn context | Cùng chủ biết handle nào và yêu cầu nào phải dọn khi setup lại hoặc EndPlay | Không chia sẻ độc quyền ba IMC với feature khác; cần router chung nếu nhiều bên cùng cần chúng |
| Thu hồi bReady trước yêu cầu gỡ mapping | Quyền sửa state hết ngay trong hợp đồng ứng dụng, không đợi rebuild cuối frame | Ready chỉ mô tả trạng thái bộ điều phối, không bảo đảm driver thiết bị hoặc asset mapping đúng |
| View chỉ đọc snapshot qua Owning Player | Widget không thành tuyến input thứ hai và không chọn nhầm Controller theo chỉ số mặc định | Một UI có focus, nút bấm hoặc CommonUI cần chính sách input/focus riêng, ngoài baseline này |

**Ngoại lệ trước kích hoạt:** Thiếu asset, sai Value Type hoặc trùng action khiến setup từ chối trước khi nhận bộ binding hợp lệ. Nếu context đã được áp dụng bởi bên khác, TryActivate không chiếm lại hoặc xóa context ấy: giữ lỗi CONTEXT_ALREADY_APPLIED để sửa ownership. Việc đã bind listener không đồng nghĩa đã có quyền xử lý: các handler vẫn qua CanHandleInput. Không dùng một lần gọi không tới handler làm bằng chứng rằng mọi binding đều đã được gỡ.

**Ngoại lệ sau khi yêu cầu đổi chế độ:** OnToggleCard đổi bCardOpen rồi gửi Add/Remove; API không trả một xác nhận rằng rebuild đã xong trong cùng lời gọi. Nếu Card=1 mà debug context chưa khớp, ghi riêng state và mapping ở đúng mốc, không sửa counter để che khoảng chuyển tiếp. Lệnh E và Tab cùng khung không thuộc oracle tuần tự; phải tách thao tác như baseline hoặc thiết kế router có thứ tự mới. Khi setup lại, mẫu trở về Browse nhưng giữ các giá trị tích lũy của Controller, không hứa rollback về B0.

## 9. Tích hợp Blueprint và view chỉ đọc

### 9.1. Gán đúng lớp, đúng asset

Sau khi tự build thành công trong môi trường thực, thực hiện:

1. Tạo `BP_CatalogInputController` kế thừa ACatalogInputController.
2. Trong Class Defaults, gán ba trường Context theo tên chính xác.
3. Gán sáu trường Action theo bảng mục 4. Kiểm tra path của asset, không chỉ nhãn.
4. Compile và lưu Blueprint Controller.
5. Tạo `BP_CatalogInputGameMode` từ ACatalogInputGameMode.
6. Đặt Player Controller Class của Blueprint mode thành BP_CatalogInputController.
7. Giữ Default Pawn Class là CatalogCameraPawn hoặc một Blueprint con không thêm input.
8. Tạo map `L_GalleryInput`, đặt một PlayerStart, chọn mode trên trong World Settings và lưu map.
9. Không đặt Controller/Pawn thứ hai tranh possession.
10. Chạy cấu hình một người Standalone; không dùng Simulate làm bằng chứng người chơi đang nhận input.

Fixture không tự tìm asset bằng chuỗi path trong constructor và không sửa setting của project lúc chạy. Việc gán trong Blueprint là một phần sản phẩm cần kiểm tra. Nếu setup báo MISSING_ACTION_0, trường đầu của danh sách là MapPanAction; đọc lỗi ở tầng đó trước khi kiểm tra vật lý camera.

Sau khi vào map, bấm vào cửa sổ game để nó nhận input, thả các phím rồi nhấn P. Trong Output Log, tìm dòng GalleryInput. Nếu không có log, xác minh Controller runtime thật, không thêm Print String ở mọi nơi rồi suy từ một Blueprint không được dùng.

### 9.2. Widget chỉ đọc tùy chọn

Tạo WBP_GalleryInputReadout với một TextBlock, không focusable. Trong BeginPlay của Blueprint Controller, vẫn gọi Parent, rồi Create Widget với Owning Player = Self và Add to Player Screen nếu là local.

Widget lấy Get Owning Player, cast CatalogInputController rồi gọi ReadState mỗi 0,2 giây bằng timer có handle. Destruct dọn đúng timer. Cast lỗi thì hiện placeholder, không đổi sang player 0 hoặc giữ Controller cũ trong GameInstance.

Giữ Input Mode Game Only của baseline; widget không có nút/binding sửa Select hay Mark. UI Only hoặc menu focus thật là hợp đồng khác.

### 9.3. Thứ tự quan sát nên dùng

Quan sát từ trong ra ngoài:

```mermaid
flowchart TD
    A["Mở đúng map và mode"] --> B["Controller Blueprint có đủ asset"]
    B --> C["Input component là Enhanced"]
    C --> D["Đúng LocalPlayer và Standalone"]
    D --> E["Bind đúng action và sự kiện"]
    E --> F["Yêu cầu System 100 và Browse 0"]
    F --> G["Input mappings được rebuild"]
    G --> H["Nhận phím sau khi viewport có focus"]
    H --> I{"Card đang mở"}
    I -->|Không| J["MapPan hoặc MapSelect"]
    I -->|Có| K["CardScroll hoặc CardMark"]
    J --> L["Guard và cập nhật dữ liệu"]
    K --> L
    L --> M["ReadState và view chỉ đọc"]
    H --> N["Tab yêu cầu thêm hoặc gỡ Card 50"]
    N --> I
```

Sơ đồ không hứa sự kiện Tab và E cùng khung được xử lý theo một thứ tự nghiệp vụ cố định. Baseline yêu cầu thao tác tách rời và thả phím giữa các bước. Nếu sản phẩm cần một thứ tự cho nhiều lệnh cùng khung, hãy đưa lệnh vào router có chính sách rõ ràng; không dựa vào thứ tự viết BindAction trong file.

## 10. Ma trận đối chiếu và bằng chứng

### 10.1. Baseline không phụ thuộc đếm frame

Mỗi lần chạy baseline bắt đầu bằng Controller mới, không lấy trạng thái còn lại từ ca trước. Thả toàn bộ phím giữa các bước, chờ thay đổi context có hiệu lực trước bước tiếp theo.

| Mốc | Thao tác | Kết quả ứng dụng kỳ vọng |
| --- | --- | --- |
| B0 | Vào đúng map, thả phím, nhấn P | Ready 1, Card 0, Cursor 0/0, Scroll 0,5, Select 0, Mark 0 |
| B1 | Nhấn-thả E một lần | Select 1, Mark 0 |
| B2 | Nhấn E rồi giữ, sau đó thả | Select 2, không tăng liên tục do vẫn giữ |
| B3 | Giữ D một khoảng rồi thả | Cursor.X tăng tới tối đa 1; Y không đổi |
| B4 | Nhấn-thả Tab, chờ rebuild | Card 1; giữ Cursor/Scroll/counter |
| B5 | Giữ W rồi thả | Scroll tăng; Cursor không đổi so với B4 |
| B6 | Nhấn-thả E | Mark 1; Select vẫn 2 |
| B7 | Giữ A rồi thả | Cursor không đổi dù Browse vẫn được cài |
| B8 | Nhấn-thả Tab, chờ rebuild | Card 0; các giá trị tích lũy giữ nguyên |
| B9 | Giữ W rồi thả | Cursor.Y tăng, Scroll không đổi |
| B10 | Nhấn-thả E | Select 3; Mark vẫn 1 |

RawMap/RawScroll không có số cố định trong oracle này. Chúng phụ thuộc số lần callback và thời gian giữ. Ở B7, RawMap có thể tăng do A không bị mapping Card cạnh tranh, trong khi Cursor không đổi nhờ guard. Đây là dấu vết hợp lệ của thiết kế.

Để kiểm tra priority W/S, so snapshot raw trước/sau một khoảng giữ W khi Card ổn định, cùng màn debug action/context; không đòi không bao giờ có callback chuyển tiếp ngay khung Tab. Nếu chỉ thấy Cursor đứng yên, bạn mới xác nhận guard hoặc kết quả ứng dụng, chưa chứng minh cơ chế consume đã định tuyến đúng.

### 10.2. Ca số học độc lập

Đây là tính logic, không phải log engine. Từ Cursor (0,0), 20 cập nhật D, dt=0,05 và speed 0,5 cho X = 20 × 0,5 × 0,05 = 0,5; Y=0.

Ca khác từ Scroll 0,5, tám cập nhật S với axis −1, dt 0,1 cho Scroll=0,5−8×0,25×0,1=0,3. Không cộng state hai ca. Runtime muốn đối chiếu số chính xác phải ghi dt/lần cập nhật thực, không chỉ wall-clock.

### 10.3. Ca lỗi cấu hình và biên

| ID | Setup riêng | Điều cần đối chiếu |
| --- | --- | --- |
| V01 | Bỏ trống BrowseContext | Không Ready; log MISSING_CONTEXT; chưa có ca bàn phím hợp lệ |
| V02 | MapPanAction trỏ tới Boolean action | Từ chối WRONG_ACTION_TYPE_0, không sửa asset ngầm |
| V03 | MapSelect và CardMark cùng một asset | Từ chối ACTIONS_MUST_BE_DISTINCT |
| V04 | W thiếu Swizzle trong Browse | Dữ liệu trục sai theo hợp đồng; sửa mapping, không đổi công thức X/Y để che |
| V05 | S có Negate ở cả mapping lẫn action | Ghi dấu thực; so lại tầng modifier, không thêm lần đảo thứ ba |
| V06 | Bỏ Pressed khỏi IA_MapSelect | Giữ E có thể tạo Triggered lặp; đây không còn là baseline một lần nhấn |
| V07 | Đang giữ W rồi mở thẻ bằng Tab | Không hứa W tiếp tục cuộn ngay; thả rồi nhấn lại theo chính sách rebuild |
| V08 | Card mở, giữ D | Cursor không đổi; RawMap có thể tăng, không coi hai counter đồng nghĩa |
| V09 | Một feature khác đã áp dụng đúng asset SystemContext | Fixture từ chối CONTEXT_ALREADY_APPLIED, không xóa context đó |
| V10 | Chạy ngoài Standalone | Guard từ chối; chưa đánh giá khả năng multiplayer |
| V11 | Cursor đã ở X=1 rồi giữ D | RawMap/input vẫn có thể hoạt động, Cursor bị clamp ở 1 |
| V12 | Dừng rồi mở phiên mới | Controller mới về state đầu; không tái dùng widget/Controller cũ |

V09 có thể được dựng trong harness có chủ đích, cài context bằng chính subsystem của player trước mốc kích hoạt fixture. Không thêm một Actor BeginPlay với delay ngẫu nhiên rồi tuyên bố thứ tự đã xác định. Nếu chưa có harness kiểm soát được mốc, ghi V09 chưa đủ điều kiện, không ghi pass từ việc đọc một if.

Mẫu chỉ kiểm tra null, loại và khác nhau của action/context trong code. Nó không duyệt toàn bộ asset để xác nhận Pressed, consume, phím hay thứ tự modifier. Vì thế V04–V06 cần editor/debug evidence riêng; ValidateAssets trả true không phủ nhận khả năng mapping sai.

### 10.4. Phiếu nghiệm thu chưa chạy

```json
{
  "fixture": "GalleryInputLab",
  "targetEngine": "5.6",
  "observedEngineBuild": null,
  "map": "L_GalleryInput",
  "netMode": "Standalone",
  "localPlayers": 1,
  "inputAssetsSaved": null,
  "nativeBuild": "NOT RUN",
  "runtimeCases": "NOT RUN",
  "evidence": {
    "runtimeControllerClass": null,
    "runtimeInputComponentClass": null,
    "contextPriorities": null,
    "firstFailingStep": null,
    "observedSnapshots": []
  }
}
```

Điền observed bằng dữ kiện thật sau khi có lần chạy. Không đổi null thành tên build dự đoán và không chép bảng kỳ vọng vào observedSnapshots.

Nếu build/UHT lỗi, lưu lỗi đầu tiên và giữ các cổng runtime ở NOT RUN. Nếu B0 chưa Ready, dừng baseline; một screenshot của widget chưa đủ cho B1. Nếu B1 đúng nhưng V06 chưa chạy, không kết luận đã xác minh toàn bộ cấu hình trigger.

### 10.5. Cổng chứng cứ của đúng lượt thử

Ghi engine patch/build, target/configuration, Controller/InputComponent runtime và các asset path của lượt đó. Các cổng dưới đây hiện đều **NOT RUN**; không dùng ảnh asset editor thay runtime mapping hoặc coi ReadState là log thiết bị.

| Cổng | Bằng chứng cần thu trước khi nhận đạt | Hiện có |
| --- | --- | --- |
| Tích hợp native | Build/UHT của đúng sáu tệp, module và macro đã đổi; không chạy binary cũ để đại diện mã mới | NOT RUN |
| Asset và setup | Chín asset đã lưu, kiểu/trigger/modifier đúng; class runtime và B0 Ready đúng nguồn | NOT RUN |
| Browse và Card | Snapshot B1–B10 theo thứ tự, thả phím giữa bước; Select/Mark không bị nhận kép | NOT RUN |
| Input và guard | Mapping/priority/action debug trong Card ổn định; raw callback tách khỏi Cursor/Scroll bị guard | NOT RUN |
| Biên và ownership | V01–V12 chạy độc lập theo điều kiện thực tạo được; V09 chưa có harness thì chưa thử | NOT RUN |
| Kết thúc và lượt mới | Binding/context do fixture quản lý được dọn, widget ngừng timer; Controller mới có state mới | NOT RUN |

Build lỗi thì dừng trước các cổng runtime. B0 chưa Ready thì chưa có baseline đầu vào hợp lệ; V04–V06 sai asset phải sửa asset và lưu, không đổi oracle theo kết quả đang thấy. Một lần Cursor đứng khi Card mở chưa xác nhận consume/priority, còn một lần priority đúng chưa xác nhận cleanup. Chỉ nhận từng cổng có chứng cứ riêng; không suy packaged, multiplayer hoặc remap bền từ ca Standalone này.

## 11. Quyền sở hữu và giới hạn

**Không ClearAllMappings:** Controller chỉ biết ba IMC của fixture, không có quyền xóa mapping của feature khác. Tham chiếu subsystem Epic mô tả remove context cụ thể và rebuild theo từng LocalPlayer. [EnhancedInputLocalPlayerSubsystem, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.6) Đây chỉ là nguồn đối chiếu, không có Python chạy trong mẫu.

AddMappingContext không cấp ticket sở hữu riêng cho mỗi caller. Nếu hai feature dùng cùng IMC, một Remove có thể ảnh hưởng cả hai. Cần owner/router chung hoặc context tách biệt, không chỉ bool riêng ở mỗi nơi.

**Binding khác context:** một bên là listener trên InputComponent, bên kia là tập mapping của player. Mẫu lưu handle từ BindAction, không dùng index array và không xóa mảng handle trước khi gỡ đăng ký thật.

HasMappingContext hỏi context có áp dụng cho chủ subsystem, không cho biết ai cài hay callback đã chạy; overload có thể trả priority. [HasMappingContext, API Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/HasMappingContext)

**Giới hạn:** Fixture chiếm Input Mode Game Only trong map riêng, không khôi phục stack focus của menu thật/CommonUI. Asset là hard reference để không trộn bài tải nội dung. Nó chỉ hỗ trợ một LocalPlayer Standalone, không có RPC/authority mạng, remap bền hoặc đo hiệu năng. Mở rộng cần ca và hợp đồng riêng; không xóa guard rồi mặc định đã hỗ trợ.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Cách sửa |
| --- | --- | --- |
| Bấm không có gì | Sai runtime class, asset chưa gán hoặc IMC chưa cài | Đọc class thật và log kích hoạt |
| NOT_ENHANCED_INPUT_COMPONENT | Default class không khớp | Sửa setting, không bỏ cast |
| W dịch ngang | Thiếu Swizzle | Sửa W→Y, kiểm tra đơn phím |
| S đi lên | Đảo dấu hai tầng | Rà action và mapping, giữ một đường đảo |
| Giữ E tăng liên tục | Thiếu Pressed hoặc bind trùng | Khôi phục trigger, một owner |
| Card mở, D sửa bản đồ | Chỉ dựa priority dù Card không map D | Giữ guard chế độ |
| Cursor ở biên không đổi | Nhầm clamp với mất input | Đọc RawMap/MapValue, thử hướng ngược |
| Toggle lặp hoặc chơi lại có nhiều callback | Trigger sai hoặc setup không dọn binding | Kiểm tra Pressed và handle sở hữu |
| Tính năng khác mất phím | ClearAllMappings hoặc dùng chung IMC | Gỡ context cụ thể, thiết kế owner chung |
| UI có focus rồi Tab không tới Controller | Đã đổi input mode | Trở về baseline hoặc thiết kế đường đóng UI mới |
| Player khác đọc nhầm view | Mặc định player 0 | Dùng Owning Player |
| Pawn không đi | Hiểu nhầm fixture dữ liệu | Đọc Cursor; camera đứng yên là đúng |

Sửa từng tầng, mở phiên mới và chạy lại đúng ca lệch. Không thay input mode, modifier và trigger cùng lúc rồi nhận rằng đã tìm được nguyên nhân.

## 13. Bài thực hành độc lập

### Bài 1. Đặt kiểu theo ý định

Chọn tên và Value Type cho bật/tắt chú giải, độ sáng một chiều, điểm chọn hai chiều và xác nhận một lần mỗi nhấn. Tách ý định khỏi phím.

### Bài 2. Trục và công thức

Ca mới có Cursor (0,1; −0,2), nhận 10 lần vector (−1,0), dt 0,04, speed 0,5. Tính kết quả. Vì sao đổi tên biến không sửa W thiếu Swizzle?

### Bài 3. Priority không khóa mọi thứ

Card 50 đang ổn định, chỉ map W/S/E; Browse 0 vẫn cài. Giữ D làm RawMap tăng nhưng Cursor không đổi. Điều gì đã được chứng minh? Cần gì để kiểm tra cạnh tranh W?

### Bài 4. Trigger một lần

Xóa Pressed khỏi MapSelect nhưng giữ bind Triggered. Phản biện cách chia count cho FPS để lấy “số nhấn”; nêu ca kiểm tra sau sửa.

### Bài 5. Dùng chung asset

A/B cùng cài IMC_GalleryCard cho một LocalPlayer. A Remove khi đóng. Vì sao bAAdded không chứng minh B an toàn? Đề xuất ownership không ClearAllMappings.

### Bài 6. Phân loại chứng cứ

Có log CONTEXTS_REQUESTED, Ready 1, ảnh asset editor và video Cursor đứng khi Card mở. Thiếu build log, debug priority và ca giữ/thả E. Viết báo cáo đúng phạm vi bằng chứng.

## 14. Câu hỏi tự kiểm tra

1. Input Action có phải một alias cố định của phím không?
2. Tạo IMC và lưu asset đã đủ để LocalPlayer dùng nó chưa?
3. Vì sao MapPan và CardScroll không nên dùng cùng Value Type chỉ để tiện copy?
4. Priority 50 có ý nghĩa tự thân là modal UI không?
5. Tại sao mẫu vừa có consume/priority vừa có guard bCardOpen?
6. Ready 1 trong ReadState xác nhận điều gì và không xác nhận điều gì?
7. Vì sao cần thả phím sau khi đổi context trong baseline?
8. Gỡ binding và gỡ context khác nhau ở đâu?
9. Một widget chỉ đọc nên lấy Controller theo quan hệ nào?
10. Một ca Standalone đạt có chứng minh server đã xác thực lệnh multiplayer không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** IA_ToggleLegend Boolean, IA_Brightness Axis1D, IA_MapPan Axis2D và IA_Confirm Boolean có Pressed. Tên theo ý định; phím nằm trong mapping.

**Bài 2.** X giảm 10×0,5×0,04=0,2, còn −0,1; Y=−0,2. Tên biến không di chuyển thành phần dữ liệu; sửa mapping để W tạo Y dương.

**Bài 3.** Callback MapPan tới và guard giữ Cursor. D không có mapping Card nên chưa thử cạnh tranh ấy. Với W cần mapping/consume/priority thực, action debug và counter trong khoảng chế độ ổn định sau rebuild; Cursor đứng một mình chưa đủ.

**Bài 4.** Tỷ lệ callback/FPS không khôi phục ranh giới nhấn/thả đã thiếu. Khôi phục Pressed, một binding, thử nhấn-thả, giữ rồi thả-nhấn lại; mỗi lần vượt ngưỡng mới chỉ thêm một.

**Bài 5.** bAAdded không nói ai khác còn cần asset. Dùng router duy nhất quản lý nhu cầu A/B và chỉ gỡ khi hết nhu cầu, hoặc context riêng nếu ý nghĩa khác; rà xung đột của thiết kế mới.

**Bài 6.** Log cho biết đã tới đường yêu cầu, ảnh editor chưa chứng minh runtime class. Báo cáo: “Đã quan sát Cursor không đổi khi Card mở trong lượt ghi; chưa đủ chứng cứ cho build, ưu tiên mapping và giữ/thả E.” Không chép expected thành observed.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Action mô tả ý định; context nối thiết bị với ý định.
2. Chưa. Cần áp dụng context vào subsystem đúng LocalPlayer và có bên nghe action.
3. Hai chiều dữ liệu khác nhau; mã đọc FVector2D và float theo hợp đồng cụ thể.
4. Không. Nó chỉ là một thứ tự tương đối trong các context của player; modal còn cần chính sách ứng dụng/focus.
5. Mapping không bao phủ mọi phím và có khung chuyển tiếp; guard bảo vệ ý nghĩa thao tác.
6. Đã đủ điều kiện để fixture gửi yêu cầu cài; chưa chứng nhận rebuild đã xong hoặc một ca bàn phím đã đạt.
7. Chính sách rebuild bỏ qua phím còn giữ cho tới release; thả rồi nhấn tạo đầu vào mới rõ ràng.
8. Một bên bỏ listener trên component, bên kia đổi nhóm mapping áp dụng cho player.
9. Owning Player của chính widget, không mặc định player 0 để che thiếu chủ.
10. Không. Mẫu không có RPC hoặc luật authority mạng; cần thiết kế và ca khác.

</details>

## 16. Checklist nghiệm thu và bàn giao

- [ ] H1, mục tiêu của ca và tên asset mô tả đúng ý định đang học.
- [ ] Sáu action có Value Type và Pressed đúng bảng, không có trigger/modifier ẩn ngoài baseline.
- [ ] W/A/S/D tạo đúng vector đơn phím trong Browse.
- [ ] CardScroll đọc một chiều, không copy nhầm Swizzle từ MapPan.
- [ ] Ba context khác nhau và chỉ do một chủ quản lý trong fixture.
- [ ] Controller runtime và InputComponent runtime đúng lớp đã cấu hình.
- [ ] Cài context cho LocalPlayer của chính Controller, không tìm player 0 dùng chung.
- [ ] Ghi priority thực và không coi Ready là bằng chứng rebuild tức thì.
- [ ] Baseline Select/Mark không cùng tăng cho một thao tác E tách rời.
- [ ] Giữ E không tạo count lặp theo frame khi Pressed đúng.
- [ ] Card mở thì cả W/S lẫn A/D đều không làm Cursor đổi, nhưng bằng chứng priority được đọc riêng.
- [ ] Cleanup chỉ gỡ context/handle do fixture sở hữu, không xóa mapping của tính năng khác.
- [ ] Widget chỉ đọc, giữ Owning Player và dọn timer của chính nó.
- [ ] Ghi engine build, cấu hình, asset path, lỗi đầu tiên và quan sát thực; giữ NOT RUN cho ca chưa chạy.

## 17. Tài liệu tham khảo chính thức

Nguồn không chứng nhận fixture đã chạy. Hướng dẫn ghim 5.6 và API ghim 5.5 hỗ trợ tra đúng phạm vi đã nêu. HasMappingContext không ghim phiên bản hiện hiển thị 5.9 khi đối chiếu; RemoveBindingByHandle được kết quả tài liệu Epic xác nhận ở nhánh 5.8. Đối chiếu header engine thực trước build, không coi API phiên bản khác là chứng nhận mẫu đã compile trên 5.6.

1. [Enhanced Input — hướng dẫn Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/enhanced-input-in-unreal-engine?application_version=5.6): bản đồ khái niệm và quy trình asset.
2. [UInputAction — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputAction?application_version=5.5): kiểu giá trị, consume và thuộc tính action.
3. [UInputMappingContext — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputMappingContext?application_version=5.5): bảng key/action và thao tác trên asset.
4. [AddMappingContext — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/AddMappingContext?application_version=5.5): cài context, priority và options.
5. [FModifyContextOptions — API Epic UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/FModifyContextOptions?application_version=5.5): rebuild và phím còn giữ.
6. [UInputTriggerPressed — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputTriggerPressed?application_version=5.5): một lần khi vượt ngưỡng.
7. [UInputModifierSwizzleAxis — API Epic UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/UInputModifierSwizzleAxis?application_version=5.5): đổi thành phần trục.
8. [EnhancedInputLocalPlayerSubsystem — tham chiếu Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/python-api/class/EnhancedInputLocalPlayerSubsystem?application_version=5.6): phạm vi LocalPlayer, remove và rebuild; không có mã Python trong fixture.
9. [RemoveBindingByHandle — API Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Plugins/EnhancedInput/UEnhancedInputComponent/RemoveBindingByHandle): gỡ một binding bằng handle.
10. [HasMappingContext — API Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Plugins/EnhancedInput/IEnhancedInputSubsystemInterface/HasMappingContext): truy vấn context và priority theo chủ subsystem.
