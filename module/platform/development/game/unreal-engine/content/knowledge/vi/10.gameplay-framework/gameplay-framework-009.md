# Theo dõi thứ tự khởi tạo để tránh truy cập hệ thống chưa sẵn sàng

> **Trọng tâm bài học:** Một tham chiếu đã được gán không chứng minh dữ liệu của đối tượng đã sẵn sàng. **Nguyên tắc cốt lõi:** Dùng thứ tự vòng đời để chọn nơi thiết lập trách nhiệm, nhưng dùng một hợp đồng readiness có thể đọc lại để quyết định lúc nào được sử dụng dữ liệu.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt đối tượng tồn tại, đã bước vào gameplay và đã chuẩn bị xong dữ liệu.
2. Đặt công việc khởi tạo vào đúng phạm vi thay vì biến constructor hoặc Construction Script thành nơi kết nối mọi hệ thống.
3. Thiết kế consumer đăng ký thay đổi rồi đọc trạng thái hiện tại, phục vụ cả người đăng ký sớm và muộn.
4. Dùng generation để từ chối kết quả chuẩn bị của lượt cũ sau reset hoặc yêu cầu thay thế.
5. Gỡ đúng đăng ký khi kết thúc và xóa dữ liệu trình bày không còn hợp lệ.
6. Thu bằng chứng theo World, instance, phase và generation; không suy một thứ tự toàn cục từ log của một lần PIE.

Bài thuộc chương **Gameplay Framework** của module Unreal Engine với Blueprint và C++. Sản phẩm thực hành là một bảng chỉ dẫn của triển lãm ảo. Bảng cần danh mục mã hiện vật từ một nguồn dữ liệu trong cùng World; nó không được tự đoán danh mục đã có chỉ vì cả hai Actor đều xuất hiện trong Outliner.

**Phạm vi kỹ thuật:** Mẫu C++ hướng tới một dự án UE 5.6, chạy Standalone một người, toàn bộ lời gọi trên game thread. Các API ghim 5.5 được ghi rõ ở phần nguồn để đối chiếu với header engine thực tế. Không có bản build, phiên PIE hay log runtime đã được thực hiện cho bài này. Mọi kết quả dưới đây là **oracle cần kiểm chứng**, không phải bằng chứng đã chạy.

## 1. Vòng đời của Actor không phải readiness của dữ liệu

Bảng chỉ dẫn cần phân biệt ba câu hỏi:

| Câu hỏi | Bằng chứng | Chưa chứng minh |
| --- | --- | --- |
| Có instance chưa? | Reference runtime đúng lớp, đúng World | Actor đã bắt đầu gameplay |
| Đã vào gameplay chưa? | Trạng thái vòng đời của Actor | Danh mục đã chuẩn bị xong |
| Có được dùng dữ liệu chưa? | Phase Ready, generation và dữ liệu hợp lệ | Nguồn sẽ Ready mãi |

Một lỗi thường gặp là lấy reference trong BeginPlay rồi dùng ngay mảng trả về. Khi rỗng, thêm Delay. Thời gian chờ chỉ là thời gian, không là điều kiện hoàn tất. Chiều ngược lại, chỉ bind sự kiện Ready cũng sai: consumer muộn có thể không bao giờ nhận sự kiện đã xảy ra.

Cần **snapshot hiện tại** cộng **thông báo khi thay đổi**. Snapshot trả lời bây giờ là gì; notification yêu cầu đọc lại, không thay cho trạng thái.

Actor Lifecycle của Epic mô tả các đường nạp level, PIE, spawn, khởi tạo component và EndPlay. Nó không hứa mọi nguồn dữ liệu Ready trước mọi consumer. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Thứ tự cục bộ của một Actor giúp chọn nơi nhận trách nhiệm. Điều kiện của dependency mới quyết định lúc được dùng kết quả.

## 2. Chọn mốc theo loại trách nhiệm

| Công việc | Nơi cân nhắc | Không được suy rộng |
| --- | --- | --- |
| Tạo default subobject | Constructor | Không đòi dịch vụ của phiên chơi |
| Thiết lập trong editor | Construction phù hợp | Không tạo side effect gameplay ngoài ý muốn |
| Kiểm tra component nội bộ | Mốc khởi tạo component | Không chứng minh Actor khác Ready |
| Attach dependency | Mốc gameplay + API attach | Dependency có thể đến trước hoặc sau |
| Chấp nhận kết quả | Điểm commit có validation | Không nhận kết quả thế hệ cũ |
| Đóng và gỡ đăng ký | API đóng/EndPlay | Không đợi destructor |

API AActor phân biệt các mốc như PostLoad, OnConstruction, PostInitializeComponents và BeginPlay; cần đối chiếu nhánh engine thực tế. [AActor — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5)

`HasActorBegunPlay()` chỉ hỏi về BeginPlay/EndPlay của Actor, không biết danh mục đã chuẩn bị. [HasActorBegunPlay — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/HasActorBegunPlay?application_version=5.5)

Tick prerequisite điều phối cập nhật theo frame, không làm request hoàn tất. Mẫu tắt Tick, không dùng tick group chữa readiness. [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6)

Không gọi BeginPlay thủ công trên dependency để ép thứ tự. Hãy định nghĩa điều kiện được phép sử dụng.

## 3. Hợp đồng của ReadinessLab

Nguồn `AGalleryReadinessSource` quản lý dữ liệu; bảng `AGalleryReadinessView` chỉ đọc nguồn đã cấu hình trong cùng World.

Để điều khiển thời điểm mà không Delay, harness tách `BeginPreparation(Codes, OutGeneration)` và `CompletePreparation(Generation)`. Khoảng giữa do người thử quyết định. **Không có I/O hay thread nền thật**; ca này chứng minh state machine, không chứng minh tải bất đồng bộ.

Bộ A là GLASS/TEXTILE/CERAMIC, bộ B là WOOD/PAPER. Danh mục hợp lệ có 1–4 FName, không None, không trùng. Bộ lỗi GLASS/GLASS. Generation tăng trên cùng instance, không bền qua World/reload.

| Phase nguồn | Ý nghĩa | Được dùng Codes? |
| --- | --- | --- |
| Cold | Chưa có kết quả | Không |
| Preparing | Đã chụp yêu cầu | Không |
| Ready | Hiện hành, qua validation | Có |
| Failed | Đã bị từ chối | Không |
| Closed | Đã kết thúc | Không |

Trước BeginPlay, snapshot là inactive/Cold/gen 0; sau BeginPlay hợp lệ là active/Cold/gen mới. View xét Closed/Failed trước cờ active.

Bất biến: bind rồi đọc; rời Ready thì bỏ nhãn cũ; cùng generation không lặp ứng dụng trong một phiên quan sát; Stop gỡ đúng handle; không truy cập UObject ngoài game thread. Counter là instrumentation, không là score hoặc lịch sử nghiệp vụ.

Weak quan sát và property TObjectPtr có vai trò khác; validity không thay phase. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

### 3.1. Luồng xử lý

```mermaid
flowchart TD
    A["View bắt đầu quan sát"] --> B{"Nguồn đúng World và hợp lệ"}
    B -->|Không| C["InvalidConfiguration"]
    B -->|Có| D["Bind một handle"]
    D --> E["Đọc snapshot hiện tại"]
    E --> F{"Nguồn đang ở phase nào"}
    F -->|Chưa bắt đầu| G["WaitingSourceBegin"]
    F -->|Cold hoặc Preparing| H["WaitingData và xóa nhãn cũ"]
    F -->|Ready| I["Kiểm tra generation và dữ liệu"]
    I --> J["Áp dụng snapshot giá trị"]
    F -->|Failed| K["SourceFailed"]
    F -->|Closed| L["SourceClosed"]
    M["Nguồn thay đổi"] --> N["Thông báo đọc lại"]
    N --> E
    G -->|Có thông báo| E
    H -->|Có thông báo| E
    J --> O["Stop hoặc EndPlay"]
    O --> P["Gỡ handle và bỏ view cũ"]
```

Sơ đồ không có một cạnh “chờ đủ một giây thì Ready”. Sự tiến triển đến Ready phải đến từ commit đúng generation.

## 4. Chuẩn bị dự án

Dùng C++ Blank `ReadinessLab`, bốn tệp:

```text
Source/ReadinessLab/
    GalleryReadinessSource.h
    GalleryReadinessSource.cpp
    GalleryReadinessView.h
    GalleryReadinessView.cpp
```

Ghép dependency vào constructor ModuleRules hiện có, không thay toàn Build.cs:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Nếu module tên khác, thay READINESSLAB_API đúng macro export. Generated include phải khớp header.

Hai Actor chỉ có scene root, không mesh/UMG; quan sát bằng snapshot và Print String. Chỉ game thread, Standalone game World. Subscriber chỉ đọc, không Destroy/chuyển level trong Broadcast. Không I/O, SaveGame, thread nền hoặc caller ngoài driver trong baseline.

IsGameWorld bao gồm PIE, không tự đồng nghĩa Standalone; mã còn kiểm tra NetMode. [IsGameWorld — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/IsGameWorld?application_version=5.5)

## 5. Sản phẩm mẫu: nguồn và view có hợp đồng readiness

### 5.1. GalleryReadinessSource.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryReadinessSource.generated.h"

UENUM(BlueprintType)
enum class EGallerySourcePhase : uint8
{
    Cold,
    Preparing,
    Ready,
    Failed,
    Closed
};

USTRUCT(BlueprintType)
struct READINESSLAB_API FGallerySourceSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    bool bGameplayActive = false;

    UPROPERTY(BlueprintReadOnly)
    int32 Generation = 0;

    UPROPERTY(BlueprintReadOnly)
    EGallerySourcePhase Phase = EGallerySourcePhase::Cold;

    UPROPERTY(BlueprintReadOnly)
    TArray<FName> Codes;

    UPROPERTY(BlueprintReadOnly)
    FString Diagnostic;
};

class AGalleryReadinessSource;

DECLARE_MULTICAST_DELEGATE_OneParam(
    FGalleryReadinessChanged,
    AGalleryReadinessSource*);

UCLASS()
class READINESSLAB_API AGalleryReadinessSource : public AActor
{
    GENERATED_BODY()

public:
    AGalleryReadinessSource();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    bool BeginPreparation(
        const TArray<FName>& RequestedCodes,
        int32& OutGeneration);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    bool CompletePreparation(int32 ExpectedGeneration);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    bool ResetPreparation();

    UFUNCTION(BlueprintPure, Category = "Gallery|Readiness")
    FGallerySourceSnapshot ReadSnapshot() const;

    UFUNCTION(BlueprintPure, Category = "Gallery|Readiness")
    FString DescribeSource() const;

    FGalleryReadinessChanged& OnStateChanged()
    {
        return StateChanged;
    }

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(Transient)
    FGallerySourceSnapshot Snapshot;

    UPROPERTY(Transient)
    TArray<FName> PendingCodes;

    bool bAcceptMutations = false;
    bool bPublishing = false;

    FGalleryReadinessChanged StateChanged;

    bool CanMutate() const;
    bool AdvanceGeneration();
    bool FailCurrentPreparation(const FString& Reason);
    void PublishState();
};
```

Snapshot chứa giá trị, không đưa quyền ghi mảng nội bộ ra ngoài. Delegate native chỉ dùng giữa các lớp C++; nó không phải một BlueprintAssignable event hay một RPC.

### 5.2. GalleryReadinessSource.cpp

```cpp
#include "GalleryReadinessSource.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"

AGalleryReadinessSource::AGalleryReadinessSource()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;

    RootComponent =
        CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
}

void AGalleryReadinessSource::BeginPlay()
{
    Super::BeginPlay();

    bAcceptMutations = false;
    PendingCodes.Reset();
    Snapshot.Codes.Reset();
    Snapshot.bGameplayActive = false;

    const UWorld* World = GetWorld();

    if (!World
        || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone)
    {
        Snapshot.Phase = EGallerySourcePhase::Failed;
        Snapshot.Diagnostic = TEXT("STANDALONE_GAME_WORLD_REQUIRED");
        PublishState();
        return;
    }

    if (!AdvanceGeneration())
    {
        Snapshot.Phase = EGallerySourcePhase::Failed;
        Snapshot.Diagnostic = TEXT("GENERATION_EXHAUSTED");
        PublishState();
        return;
    }

    bAcceptMutations = true;
    Snapshot.bGameplayActive = true;
    Snapshot.Phase = EGallerySourcePhase::Cold;
    Snapshot.Diagnostic = TEXT("WAITING_FOR_PREPARATION");

    UE_LOG(
        LogTemp,
        Log,
        TEXT("[ReadinessSource] BeginPlay %s"),
        *DescribeSource());

    PublishState();
}

bool AGalleryReadinessSource::CanMutate() const
{
    if (!IsInGameThread()
        || !bAcceptMutations
        || bPublishing
        || !Snapshot.bGameplayActive)
    {
        return false;
    }

    const UWorld* World = GetWorld();

    return World
        && World->IsGameWorld()
        && World->GetNetMode() == NM_Standalone;
}

bool AGalleryReadinessSource::AdvanceGeneration()
{
    if (Snapshot.Generation >= MAX_int32)
    {
        return false;
    }

    ++Snapshot.Generation;
    return true;
}

bool AGalleryReadinessSource::BeginPreparation(
    const TArray<FName>& RequestedCodes,
    int32& OutGeneration)
{
    OutGeneration = 0;

    if (!CanMutate() || !AdvanceGeneration())
    {
        return false;
    }

    PendingCodes = RequestedCodes;
    Snapshot.Codes.Reset();
    Snapshot.Phase = EGallerySourcePhase::Preparing;
    Snapshot.Diagnostic = TEXT("PREPARATION_PENDING");
    OutGeneration = Snapshot.Generation;

    PublishState();
    return true;
}

bool AGalleryReadinessSource::FailCurrentPreparation(
    const FString& Reason)
{
    PendingCodes.Reset();
    Snapshot.Codes.Reset();
    Snapshot.Phase = EGallerySourcePhase::Failed;
    Snapshot.Diagnostic = Reason;

    PublishState();
    return false;
}

bool AGalleryReadinessSource::CompletePreparation(
    int32 ExpectedGeneration)
{
    if (!CanMutate()
        || Snapshot.Phase != EGallerySourcePhase::Preparing
        || ExpectedGeneration <= 0
        || ExpectedGeneration != Snapshot.Generation)
    {
        return false;
    }

    if (PendingCodes.Num() < 1 || PendingCodes.Num() > 4)
    {
        return FailCurrentPreparation(TEXT("CODE_COUNT_OUT_OF_RANGE"));
    }

    TSet<FName> UniqueCodes;

    for (const FName Code : PendingCodes)
    {
        if (Code.IsNone())
        {
            return FailCurrentPreparation(TEXT("EMPTY_CODE"));
        }

        if (UniqueCodes.Contains(Code))
        {
            return FailCurrentPreparation(TEXT("DUPLICATE_CODE"));
        }

        UniqueCodes.Add(Code);
    }

    Snapshot.Codes = PendingCodes;
    PendingCodes.Reset();
    Snapshot.Phase = EGallerySourcePhase::Ready;
    Snapshot.Diagnostic = TEXT("READY");

    PublishState();
    return true;
}

bool AGalleryReadinessSource::ResetPreparation()
{
    if (!CanMutate() || !AdvanceGeneration())
    {
        return false;
    }

    PendingCodes.Reset();
    Snapshot.Codes.Reset();
    Snapshot.Phase = EGallerySourcePhase::Cold;
    Snapshot.Diagnostic = TEXT("RESET_WAITING_FOR_PREPARATION");

    PublishState();
    return true;
}

FGallerySourceSnapshot
AGalleryReadinessSource::ReadSnapshot() const
{
    return Snapshot;
}

FString AGalleryReadinessSource::DescribeSource() const
{
    FString CodesText;

    for (const FName Code : Snapshot.Codes)
    {
        if (!CodesText.IsEmpty())
        {
            CodesText += TEXT(",");
        }

        CodesText += Code.ToString();
    }

    return FString::Printf(
        TEXT("World=%s Source=%s Active=%d Gen=%d Phase=%s")
        TEXT(" Codes=[%s] Diagnostic=%s"),
        *GetNameSafe(GetWorld()),
        *GetName(),
        Snapshot.bGameplayActive ? 1 : 0,
        Snapshot.Generation,
        *UEnum::GetValueAsString(Snapshot.Phase),
        *CodesText,
        *Snapshot.Diagnostic);
}

void AGalleryReadinessSource::PublishState()
{
    const bool bWasPublishing = bPublishing;
    bPublishing = true;
    StateChanged.Broadcast(this);
    bPublishing = bWasPublishing;
}

void AGalleryReadinessSource::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAcceptMutations = false;
    PendingCodes.Reset();
    Snapshot.Codes.Reset();
    Snapshot.bGameplayActive = false;

    if (Snapshot.Generation < MAX_int32)
    {
        ++Snapshot.Generation;
    }

    Snapshot.Phase = EGallerySourcePhase::Closed;
    Snapshot.Diagnostic = TEXT("SOURCE_END_PLAY");

    UE_LOG(
        LogTemp,
        Log,
        TEXT("[ReadinessSource] EndPlay %s"),
        *DescribeSource());

    PublishState();
    StateChanged.Clear();

    Super::EndPlay(EndPlayReason);
}
```

### 5.3. Những ranh giới của nguồn

BeginPreparation nhận và chụp yêu cầu, chưa đánh Ready. Complete có hai loại false: ticket/phase sai thì không xử lý; ticket hiện hành nhưng nội dung sai thì chuyển Failed và thông báo. Vì vậy không assert “false luôn giữ nguyên mọi field”.

Reset tăng generation, không đặt về 0. Nếu không thể tăng, mutator từ chối thay vì wrap. Một ticket chỉ có nghĩa đối với đúng instance nguồn.

Mẫu giữ Cold ở BeginPlay để người học chủ động tạo khoảng giữa Begin và Complete mà không Delay. Đây là harness trạng thái, không chứng minh lịch I/O hoặc thread thực.

Trong Broadcast, mutator bị chặn. Subscriber của fixture chỉ đọc; không phá hủy nguồn/chuyển level trong callback. Nếu muốn phản hồi bằng lệnh mới, thiết kế một điểm điều phối riêng. Không dựa vào thứ tự subscriber của multicast. [Multicast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6)

## 6. Consumer: bind trước, đọc sau, cleanup theo handle

### 6.1. GalleryReadinessView.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryReadinessSource.h"
#include "GalleryReadinessView.generated.h"

UENUM(BlueprintType)
enum class EGalleryViewPhase : uint8
{
    Stopped,
    InvalidConfiguration,
    SourceUnavailable,
    WaitingSourceBegin,
    WaitingData,
    Ready,
    SourceFailed,
    SourceClosed
};

USTRUCT(BlueprintType)
struct READINESSLAB_API FGalleryViewSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    EGalleryViewPhase Phase = EGalleryViewPhase::Stopped;

    UPROPERTY(BlueprintReadOnly)
    int32 SourceGeneration = 0;

    UPROPERTY(BlueprintReadOnly)
    TArray<FName> VisibleCodes;

    UPROPERTY(BlueprintReadOnly)
    int32 ReadyApplications = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 AcceptedNotifications = 0;

    UPROPERTY(BlueprintReadOnly)
    FString Diagnostic;
};

UCLASS()
class READINESSLAB_API AGalleryReadinessView : public AActor
{
    GENERATED_BODY()

public:
    AGalleryReadinessView();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    bool StartObserving();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    void StopObserving();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Readiness")
    bool RefreshView();

    UFUNCTION(BlueprintPure, Category = "Gallery|Readiness")
    FGalleryViewSnapshot ReadView() const;

    UFUNCTION(BlueprintPure, Category = "Gallery|Readiness")
    FString DescribeView() const;

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(EditInstanceOnly, Category = "Gallery|Readiness")
    TObjectPtr<AGalleryReadinessSource> ConfiguredSource = nullptr;

    UPROPERTY(EditAnywhere, Category = "Gallery|Readiness")
    bool bAutoObserve = true;

    UPROPERTY(Transient)
    FGalleryViewSnapshot View;

    TWeakObjectPtr<AGalleryReadinessSource> BoundSource;
    FDelegateHandle ChangeHandle;

    bool bViewActive = false;
    bool bObserving = false;
    int32 LastAppliedGeneration = INDEX_NONE;

    void DetachFromBoundSource();

    void HandleSourceChanged(
        AGalleryReadinessSource* Sender);
};
```

`ConfiguredSource` là tham chiếu cấu hình tới Actor được đặt trong level; `BoundSource` ghi nguồn mà phiên quan sát hiện tại thực sự đã bind. Không dùng giá trị cấu hình vừa thay để gỡ đăng ký khỏi một đối tượng khác với đối tượng đã đăng ký.

Hai counter chỉ thuộc **một phiên quan sát**. Gọi StartObserving lần nữa sẽ detach và bắt đầu một phiên mới, đặt lại cả hai về 0. Vì vậy không cộng counter của hai phiên như thể đó là một chuỗi lịch sử chung.

### 6.2. GalleryReadinessView.cpp

```cpp
#include "GalleryReadinessView.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"

AGalleryReadinessView::AGalleryReadinessView()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;

    RootComponent =
        CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
}

void AGalleryReadinessView::BeginPlay()
{
    Super::BeginPlay();

    bViewActive = true;

    if (bAutoObserve)
    {
        StartObserving();
    }
}

void AGalleryReadinessView::DetachFromBoundSource()
{
    AGalleryReadinessSource* Source = BoundSource.Get();

    if (IsValid(Source) && ChangeHandle.IsValid())
    {
        Source->OnStateChanged().Remove(ChangeHandle);
    }

    ChangeHandle.Reset();
    BoundSource.Reset();
}

void AGalleryReadinessView::StopObserving()
{
    bObserving = false;
    DetachFromBoundSource();

    LastAppliedGeneration = INDEX_NONE;
    View = FGalleryViewSnapshot{};
    View.Phase = EGalleryViewPhase::Stopped;
    View.Diagnostic = TEXT("OBSERVATION_STOPPED");
}

bool AGalleryReadinessView::StartObserving()
{
    if (!IsInGameThread() || !bViewActive)
    {
        return false;
    }

    StopObserving();

    UWorld* World = GetWorld();
    AGalleryReadinessSource* Source = ConfiguredSource.Get();

    if (!World
        || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone
        || !IsValid(Source)
        || Source->GetWorld() != World)
    {
        View.Phase = EGalleryViewPhase::InvalidConfiguration;
        View.Diagnostic = TEXT("SOURCE_OR_WORLD_INVALID");
        return false;
    }

    BoundSource = Source;
    bObserving = true;

    ChangeHandle = Source->OnStateChanged().AddUObject(
        this,
        &AGalleryReadinessView::HandleSourceChanged);

    RefreshView();

    UE_LOG(
        LogTemp,
        Log,
        TEXT("[ReadinessView] Start %s"),
        *DescribeView());

    return true;
}

void AGalleryReadinessView::HandleSourceChanged(
    AGalleryReadinessSource* Sender)
{
    if (!bViewActive || !bObserving)
    {
        return;
    }

    AGalleryReadinessSource* Source = BoundSource.Get();

    if (Source != Sender)
    {
        if (!IsValid(Source))
        {
            RefreshView();
        }

        return;
    }

    if (View.AcceptedNotifications < MAX_int32)
    {
        ++View.AcceptedNotifications;
    }

    RefreshView();
}

bool AGalleryReadinessView::RefreshView()
{
    if (!IsInGameThread() || !bViewActive || !bObserving)
    {
        return false;
    }

    View.VisibleCodes.Reset();
    View.SourceGeneration = 0;
    View.Diagnostic.Reset();

    AGalleryReadinessSource* Source = BoundSource.Get();

    if (!IsValid(Source))
    {
        View.Phase = EGalleryViewPhase::SourceUnavailable;
        View.Diagnostic = TEXT("BOUND_SOURCE_UNAVAILABLE");
        return false;
    }

    const FGallerySourceSnapshot Current =
        Source->ReadSnapshot();

    View.SourceGeneration = Current.Generation;

    if (Current.Phase == EGallerySourcePhase::Closed)
    {
        View.Phase = EGalleryViewPhase::SourceClosed;
        View.Diagnostic = Current.Diagnostic;
        return false;
    }

    if (Current.Phase == EGallerySourcePhase::Failed)
    {
        View.Phase = EGalleryViewPhase::SourceFailed;
        View.Diagnostic = Current.Diagnostic;
        return false;
    }

    if (!Current.bGameplayActive)
    {
        View.Phase = EGalleryViewPhase::WaitingSourceBegin;
        View.Diagnostic = TEXT("SOURCE_HAS_NOT_ENTERED_GAMEPLAY");
        return false;
    }

    if (Current.Phase == EGallerySourcePhase::Cold
        || Current.Phase == EGallerySourcePhase::Preparing)
    {
        View.Phase = EGalleryViewPhase::WaitingData;
        View.Diagnostic = Current.Diagnostic;
        return false;
    }

    if (Current.Phase != EGallerySourcePhase::Ready
        || Current.Generation <= 0
        || Current.Codes.IsEmpty())
    {
        View.Phase = EGalleryViewPhase::SourceFailed;
        View.Diagnostic = TEXT("READY_SNAPSHOT_INVALID");
        return false;
    }

    View.VisibleCodes = Current.Codes;
    View.Phase = EGalleryViewPhase::Ready;
    View.Diagnostic = TEXT("SHOWING_CURRENT_GENERATION");

    if (LastAppliedGeneration != Current.Generation)
    {
        LastAppliedGeneration = Current.Generation;

        if (View.ReadyApplications < MAX_int32)
        {
            ++View.ReadyApplications;
        }
    }

    return true;
}

FGalleryViewSnapshot AGalleryReadinessView::ReadView() const
{
    return View;
}

FString AGalleryReadinessView::DescribeView() const
{
    FString CodesText;

    for (const FName Code : View.VisibleCodes)
    {
        if (!CodesText.IsEmpty())
        {
            CodesText += TEXT(",");
        }

        CodesText += Code.ToString();
    }

    return FString::Printf(
        TEXT("World=%s View=%s Phase=%s Gen=%d")
        TEXT(" Codes=[%s] Applied=%d Notices=%d Diagnostic=%s"),
        *GetNameSafe(GetWorld()),
        *GetName(),
        *UEnum::GetValueAsString(View.Phase),
        View.SourceGeneration,
        *CodesText,
        View.ReadyApplications,
        View.AcceptedNotifications,
        *View.Diagnostic);
}

void AGalleryReadinessView::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bViewActive = false;
    StopObserving();

    UE_LOG(
        LogTemp,
        Log,
        TEXT("[ReadinessView] EndPlay %s"),
        *DescribeView());

    Super::EndPlay(EndPlayReason);
}
```

### 6.3. Đọc đúng hợp đồng attach và cleanup

Bind rồi đọc phục vụ hai trường hợp: consumer sớm nhận thay đổi về sau, consumer muộn đọc được Ready hiện có. Hai bước đồng bộ trên game thread, không là chứng minh xử lý mọi interleaving đa luồng. Binding UObject và handle phục vụ đăng ký phù hợp với loại đối tượng. [Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?application_version=5.6)

Refresh chỉ dựng view. ReadyApplications tăng tối đa một lần cho cùng generation trong một phiên quan sát; nó không là score hay event log. StartObserving là phiên mới và reset counters. Nguồn không được sửa dữ liệu Ready mà giữ nguyên generation nếu vẫn muốn dùng khóa này.

EndPlay khóa active trước detach. Khi nguồn Destroy, weak có thể không resolve được; view được phép SourceUnavailable thay cho SourceClosed, nhưng Codes phải rỗng. Không ép đọc Actor đang kết thúc để có phase đẹp, cũng không assert notification counter của Destroy luôn tăng một.

Nếu nguồn đã không hợp lệ, detach chỉ reset handle/weak cục bộ, không dereference nó. ConfiguredSource khác BoundSource: phải gỡ ở nguồn thực đã đăng ký.

ResetPreparation trong cùng gameplay giữ subscription và tăng generation. EndPlay/stream-in là ca khác: nguồn xóa delegate khi kết thúc. Coordinator phải xác định nguồn hiện hành và gọi StartObserving lại nếu view sống xuyên chu kỳ. Mẫu không tự tìm Actor thay thế hay bảo đảm tái attach qua streaming.

## 7. Dựng level và graph thử không dùng Delay

### 7.1. Tích hợp

Thêm bốn tệp, sửa export macro/dependency và build. Nếu UHT/compiler lỗi, dừng trước runtime, lưu lỗi đầu tiên. Tạo Blueprint con từ hai lớp, không thêm BeginPlay tùy biến vào chúng trong baseline.

Tạo map `L_ReadinessLab`, đặt đúng một source và một view. Gán ConfiguredSource của view tới source đó, giữ AutoObserve bật. Hai Actor không nhận input. Lưu map/Blueprint, chạy game World Standalone với PlayerController phù hợp.

Trong Level Blueprint, tạo reference tới đúng hai instance đã đặt; không tìm phần tử đầu bằng GetAllActors. Có thể nối các custom event dưới đây tới phím hoặc console debug cục bộ. Xác minh đường input riêng, không phán readiness từ một phím chưa kích hoạt được.

### 7.2. Biến và logger

Giữ hai Integer `TokenA`, `TokenB` mặc định 0; bool của từng lời gọi in riêng. Custom event `DumpState` kiểm tra IsValid rồi in DescribeSource/DescribeView cùng nhãn case. Nguồn đã không hợp lệ chỉ in unavailable, không gọi qua reference cũ.

Logger không tự Start, Begin hoặc Complete để làm state đẹp. Get/Describe chỉ đọc.

### 7.3. Recipe của các event

| Event | Các node theo thứ tự |
| --- | --- |
| BeginA | BeginPreparation với Make Array FName GLASS/TEXTILE/CERAMIC; lưu OutGeneration vào TokenA; in bool; DumpState |
| CompleteA | CompletePreparation(TokenA); in bool; DumpState; không gọi BeginA lại |
| BeginB | BeginPreparation với WOOD/PAPER; lưu vào TokenB, giữ TokenA; in bool; DumpState |
| CompleteB | CompletePreparation(TokenB); in bool; DumpState |
| ResetSource | ResetPreparation; in bool; DumpState; giữ ticket cũ để thử từ chối |
| StopView | StopObserving; DumpState |
| StartView | StartObserving; in bool; DumpState |
| RefreshViewOnly | RefreshView; in bool; DumpState |
| InvalidData | BeginPreparation với GLASS/GLASS; giữ token riêng; nếu nhận thì Complete đúng token; in hai bool riêng |
| DestroySourceOnly | Ca độc lập: IsValid rồi Destroy nguồn; sau đó chỉ đọc view còn sống, không gọi getter nguồn |

Không nối mọi ca thành một chuỗi trong BeginPlay rồi nhận đã thử mọi lịch khởi tạo.

### 7.4. Điều phải ghi

Ghi engine/configuration, World, NetMode và instance của từng dòng. View bind trước nguồn BeginPlay có thể nhận thông báo Cold; bind sau thì đọc Cold ngay. Vì thế counter notification ban đầu không có một số cố định cho mọi lịch. Oracle quan trọng là Cold không hiện Codes và Complete đúng ticket làm view bắt kịp dữ liệu.

## 8. Ma trận nghiệm thu độc lập

Mỗi ca bắt đầu một phiên mới trừ khi ghi rõ tiếp tục. Không có Blueprint khác gọi mutator. Sau BeginPlay, nguồn mới Cold gen 1. Mọi bảng dưới là **kỳ vọng chưa chạy**.

### 8.1. Consumer đang chờ

| Bước | Thao tác | Kỳ vọng |
| --- | --- | --- |
| A0 | Dump sau hai BeginPlay | Source Cold gen 1; view WaitingData, Codes rỗng, Applied 0 |
| A1 | BeginA | true, Preparing gen 2, TokenA=2; view vẫn rỗng |
| A2 | CompleteA | true, Ready gen 2, ba mã A; view Ready, Applied 1 |
| A3 | Refresh hai lần | Không đổi source; Applied vẫn 1 |
| A4 | CompleteA lần nữa | false vì không Preparing; không event Ready mới |

Ở A1/A2, so delta notification với ngay trước bước, không suy counter đầu từ thứ tự BeginPlay của máy khác.

### 8.2. Consumer muộn

Ca B: StopView; BeginA và CompleteA khi không quan sát; xác nhận source Ready rồi StartView. View phải Ready A ngay, Applied=1, Notices=0. Refresh tiếp giữ nguyên.

Nếu phải chuẩn bị lại mới hiển thị, consumer còn phụ thuộc sự kiện đã bỏ lỡ. Notices=0 không nghĩa chưa đọc: lần đọc ngay sau bind không phải notification.

### 8.3. Yêu cầu bị thay thế

Ca C: BeginA giữ token 2; BeginB giữ token 3. Complete token 2 phải false, vẫn Preparing gen 3. Complete token 3 true, Ready WOOD/PAPER. View không bao giờ công bố Ready A từ callback cũ.

Một ô PendingCodes thể hiện chính sách một yêu cầu hiện hành. Nó không quản lý nhiều công việc độc lập song song.

### 8.4. Reset và khởi tạo lại dữ liệu

Ca D: A Ready gen 2 → Reset true, Cold gen 3 và Codes rỗng → Complete token 2 false → BeginB gen 4 → Complete token 4 Ready B. Trong cùng phiên quan sát, Applied từ 1 thành 2 ở lần Ready mới, không tăng ở Reset.

Snapshot A do logger giữ có thể còn nguyên như dữ liệu lịch sử; không dùng nó làm hiện tại sau Reset.

### 8.5. Dữ liệu sai rồi phục hồi

Ca E: Begin GLASS/GLASS true, Complete đúng ticket false nhưng chuyển Failed/DUPLICATE_CODE; view SourceFailed và rỗng. BeginB/CompleteB ở generation mới đưa về Ready.

Thử riêng mảng rỗng, có None và năm mã: diagnostic theo CODE_COUNT_OUT_OF_RANGE hoặc EMPTY_CODE. Không cộng các ca ấy vào generation của baseline.

### 8.6. Hai view và teardown

Ca F: hai view cùng source; Stop ViewA; BeginA/CompleteA. A phải Stopped, B Ready. Start A lại thì A bắt kịp Ready ngay. Điều này phân biệt Remove handle của mình với Clear toàn danh sách.

| Ca riêng | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| G1 | Thiếu ConfiguredSource | Start false, InvalidConfiguration |
| G2 | Nguồn khác World trong harness hợp lệ | Từ chối trước bind; không tự chọn nguồn khác |
| G3 | Destroy view, nguồn còn sống | Không còn đăng ký do view ấy quản lý |
| G4 | Destroy nguồn, view còn sống | Codes rỗng; Closed hoặc Unavailable tùy khả năng resolve |
| G5 | Dừng PIE/đổi level | Không dùng reference và callback cũ làm phiên mới |
| G6 | Cấu hình mạng | Không nhận Standalone baseline đạt; mutator bị guard |

G2 có thể giữ NOT RUN nếu chưa có harness hợp lệ; không cố tạo reference trái quy trình. G4 không bắt buộc một giá trị notification counter.

### 8.7. Phiếu chứng cứ

```json
{
  "caseId": "B_LateSubscriber",
  "enginePatchBuild": null,
  "configuration": null,
  "worldAndInstances": null,
  "plannedInput": {
    "codes": ["GLASS", "TEXTILE", "CERAMIC"],
    "viewStoppedDuringCompletion": true
  },
  "expectedAfterStart": {
    "phase": "Ready",
    "applications": 1,
    "notifications": 0
  },
  "evidence": {
    "build": "NOT RUN",
    "setup": "NOT RUN",
    "runtime": "NOT RUN",
    "observed": null
  }
}
```

Input là kế hoạch, không là bằng chứng đã thao tác. Build chưa đạt thì các cổng runtime vẫn NOT RUN; giữ lỗi đầu tiên. Khi có lượt chạy thật, ghi observed của đúng ca, không sao chép oracle.

### 8.8. Cổng dừng và hồ sơ của đúng lượt thử

Bộ hồ sơ gắn với bốn tệp source, dependency hiện có, hai Blueprint con, map và driver của mục 7. Ghi engine patch/build đầy đủ, target/configuration, World, NetMode và identity của source/view. Không ghép log hai phiên PIE chỉ vì tên Actor giống nhau. Bảng dưới là kế hoạch thu bằng chứng, chưa phải kết quả của fixture.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp | Log UHT/compiler của bốn tệp và binary đang chạy, đúng macro/module | NOT RUN |
| Setup | Đúng một nguồn, view trỏ đúng instance cùng World, Standalone và đường kích hoạt driver hoạt động | NOT RUN |
| Sớm và muộn | A0–A4 và ca B riêng; Applied không tăng do Refresh, B bắt kịp với Notices=0 | NOT RUN |
| Thế hệ hiện hành | Ca C/D giữ cả ticket cũ lẫn mới, bool và snapshot trước/sau mỗi Complete | NOT RUN |
| Dữ liệu bị từ chối | Ca E ghi diagnostic, phase Failed và Codes rỗng; các input lỗi là lượt riêng | NOT RUN |
| Quyền đăng ký | Ca F có hai view, Stop A không ngăn B nhận Ready; không dùng một view thay cho chứng cứ hai bên | NOT RUN |
| Kết thúc và attach mới | G3–G5 giữ kết quả view còn sống, không dereference source cũ; stream-in chỉ nhận sau ca coordinator riêng | NOT RUN |

Nếu build lỗi, dừng trước runtime và giữ lỗi đầu tiên; không chạy binary cũ rồi báo source mới đạt. Nếu không tạo được điều kiện khác World của G2 hoặc một vòng stream-in hợp lệ, giữ ca đó chưa thực hiện. Với A0, ghi counter ban đầu thay vì ép một số notification cố định; với B, Stop trước khi nguồn hoàn tất và Start sau đó mới tạo đúng điều kiện consumer muộn.

Mỗi hàng chỉ nhận PASS khi có quan sát của chính cổng ấy. Harness Complete do người thử điều khiển không chứng minh một tác vụ I/O thật đã kết thúc; hai cửa sổ đồng thời cũng chưa là late join. Khi một oracle lệch, lưu snapshot và thao tác ở bước lệch đầu, không gọi Begin lại để phát event rồi dùng ảnh Ready cuối thay cho ca ban đầu.

## 9. Lựa chọn thiết kế và ngoại lệ

1. **Snapshot + notification:** người đến muộn lấy được hiện tại; người đến sớm biết lúc cần đọc lại. Đánh đổi: không có lịch sử đầy đủ mọi chuyển tiếp; muốn audit phải lưu event log riêng.
2. **Một phiên quan sát, một handle:** Start detach trước khi bind. Đánh đổi: Start là phiên mới, counter reset; Refresh mới là thao tác giữ phiên hiện hành.
3. **Generation theo instance:** chặn ticket cũ sau yêu cầu thay thế/reset. Đánh đổi: không là ID bền qua World, không thay validation nội dung hay registry nhiều job song song.
4. **Dependency truyền rõ:** view biết đúng nguồn, không lấy phần tử đầu của một tìm kiếm toàn World. Đánh đổi: thiếu cấu hình phải báo lỗi, không tự chọn nguồn khác.
5. **Rời Ready là bỏ dữ liệu cũ:** quyền sử dụng theo nghiệp vụ không đợi GC. Đánh đổi: view rỗng không chứng minh mọi allocation đã được giải phóng.

**Ngoại lệ cần giữ:** ticket stale false không thay state; ticket hiện hành có dữ liệu sai false nhưng chuyển Failed. Thiếu nguồn khi Start tạo InvalidConfiguration. Begin/Complete không được nhận trong Broadcast hoặc sau teardown. Những đường ấy có trong mã nhưng chưa có chứng cứ runtime.

Nếu thêm subscriber có side effect phá hủy nguồn, đổi level hoặc gọi mutator lồng, phải thiết kế lại điểm điều phối. Không xem cờ bPublishing của fixture là một bộ xử lý mọi kiểu tái nhập.

### 9.1. Bàn giao ca đầu-cuối và ranh giới của kết quả false

Baseline đầu-cuối nhận bộ A GLASS/TEXTILE/CERAMIC trong cùng World: source Cold gen 1, Begin nhận gen 2, Complete đúng ticket công bố Ready và view hiện ba mã với Applied=1. Sản phẩm bàn giao là source, cấu hình map/driver và hồ sơ A/B/C/D/E/F, không chỉ một sự kiện Ready. Ca muộn B cho thấy điều mà A không chứng minh: view nhận snapshot ngay khi attach dù không dự phần notification của lần hoàn tất.

Năm lựa chọn ở trên giải quyết năm rủi ro khác nhau. Thêm generation không giúp consumer chỉ bind sự kiện đọc được quá khứ; thêm snapshot không tự gỡ subscription; dùng weak không tự xóa Codes đã sao chép. Vì vậy, khi thay một cơ chế phải đối chiếu lại cả đường nhận trách nhiệm lẫn đường bỏ quyền dùng, không xem một guard như giải pháp chung cho lifecycle.

**Từ chối trước xử lý khác với từ chối một kết quả hiện hành:** Complete ticket cũ trả false mà không PublishState; Complete ticket hiện hành với None hoặc mã trùng lại chuyển Failed và PublishState rồi trả false. StartObserving có thể trả true sau khi đăng ký thành công dù Refresh nhận WaitingData hoặc SourceFailed; bool đó không chứng nhận dữ liệu Ready. Caller cần ghi bool cùng phase/diagnostic của đúng lần gọi, không dùng một quy tắc “false thì retry, true thì hiển thị”.

**Lỗi setup và teardown không được chữa bằng side effect ẩn:** thiếu ConfiguredSource thì sửa cấu hình và Start lại có chủ đích, không tìm tùy tiện nguồn khác. Source đã EndPlay thì quyền dùng dữ liệu cũ chấm dứt dù bộ nhớ hoặc tên instance còn đó; mẫu không tự tái attach sau stream-in. Nếu muốn coordinator tự retry, phải thiết kế thời hạn, định danh nguồn hiện hành và thao tác hủy đăng ký cũ riêng. Những đường này chỉ được phân tích từ mã, chưa có chứng cứ runtime.

## 10. Chẩn đoán bằng chứng theo lớp

Khi gặp “chỉ chạy lần thứ hai”, ghi World, NetMode, class và runtime instance trước. Không so log Editor với PIE như cùng một chủ thể.

Sau đó phân loại:

- Thiếu reference: cấu hình/discovery.
- Reference không hợp lệ: lifetime.
- Chưa vào gameplay: điều kiện vòng đời.
- Preparing: request chưa commit.
- Failed: đã có kết quả từ chối.
- Ready mà view trống: đường bind, snapshot hoặc cổng đọc.

Nếu nguồn Ready mà view vẫn chờ, gọi RefreshViewOnly trong harness. Nếu nó bắt kịp, tìm binding bị thiếu hoặc bị gỡ; nếu không, xem snapshot/cổng đọc. Đừng phát lại công việc nguồn chỉ để tạo một event.

Logger chỉ lấy snapshot và in, không tự Start hay Complete khi thấy thiếu dữ liệu. Getter tự khởi tạo sẽ làm công cụ quan sát che lỗi.

Một dòng log cho biết điều đã quan sát trong một lượt. Nó không là bằng chứng cho mọi lịch khởi tạo, mọi thiết bị hoặc mọi instance mạng.

## 11. Mạng, nhiều dependency và timeout

Native Broadcast ở đây chỉ gọi listener cục bộ. Mẫu bReplicates=false và chặn mutator ngoài Standalone; bật replication không tự tạo phiên bản mạng đúng. [Replicate Actor Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6)

Không suy thứ tự quan sát client từ thứ tự ghi server. Tài liệu Epic mô tả giới hạn thứ tự RepNotify/property/RPC. [Replicated Object Execution Order — trang hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine)

UI cần catalog và personal snapshot phải kiểm tra đúng owning player, cùng ID lượt và chưa teardown. Có thể hiện phần chung đã sẵn sàng trong khi phần cá nhân còn placeholder. Hai Actor đã BeginPlay chưa làm hai snapshot cùng lượt.

Dependency graph phải có hướng: catalog không nên đợi view render trong khi view đợi catalog Ready. Nếu cần người dùng xác nhận, đặt trạng thái xác nhận riêng thay vì gọi cả hai là Ready.

Timeout chỉ nói chưa đạt điều kiện trong budget chờ, không tự chứng minh nguyên nhân. Nếu thêm timeout, phải định nghĩa ai vô hiệu generation, có còn được commit hay không và ai được retry; không dùng timer hết hạn để tự đánh Ready.

Đây là định hướng mở rộng, không phải mã mạng/async đã triển khai hay được kiểm thử trong ReadinessLab.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân | Hệ quả | Cách sửa trong phạm vi bài |
| --- | --- | --- | --- |
| Có reference nên đọc Codes ngay | Trộn tồn tại với readiness | Dùng mảng chưa chuẩn bị hoặc mảng cũ | Đọc phase/generation; chỉ hiện khi Ready |
| Thêm Delay vào BeginPlay của view | Thay điều kiện bằng thời gian đã thấy trên một máy | Lỗi phụ thuộc thiết bị và cách chạy | Bind rồi đọc snapshot; commit nguồn bằng điều kiện thật |
| Chỉ bind Ready, không đọc hiện tại | Giả mọi consumer đều đến sớm | Consumer muộn chờ vô hạn | Gọi Refresh ngay sau bind |
| Refresh lại làm tăng score | Dùng query như event nghiệp vụ | Nhân đôi tác dụng khi UI mở lại | Query chỉ dựng view; side effect cần khóa riêng |
| StartObserving liên tiếp tạo nhiều callback | Không detach handle cũ | Một lần đổi state kích nhiều handler | Stop phiên cũ trước khi AddUObject |
| ViewA Stop làm ViewB ngừng cập nhật | Consumer Clear toàn delegate nguồn | Phá đăng ký không thuộc mình | Remove bằng đúng handle của ViewA |
| Complete ticket cũ vẫn đưa A lên bảng | Thiếu generation hoặc không kiểm tra phase | Kết quả cũ thay kết quả hiện hành | Kiểm tra ticket dương, trùng generation và Preparing |
| Reset đặt generation về 0 | Tái sử dụng ticket giữa các lượt | Callback cũ có thể trùng khóa mới | Tăng generation; không wrap số |
| Preparing vẫn hiện nhãn Ready cũ | Không xóa dữ liệu trình bày khi rời Ready | UI thể hiện một kết quả không còn quyền sử dụng | Reset VisibleCodes trước mỗi lần đọc |
| Mảng lỗi bị xem là “chưa tải xong” | Không có Failed và diagnostic | Poll mãi cho cấu hình không thể hợp lệ | Commit Failed với lý do và cho retry tường minh |
| Gỡ binding bằng ConfiguredSource mới | Không lưu nguồn thực đã bind | Handle ở nguồn cũ vẫn tồn tại | Dùng BoundSource cho detach |
| Một dòng log PIE thành thứ tự toàn cục | Chỉ quan sát một lần, không ghi World/instance | Sửa sai lớp hoặc sai môi trường | Ghi context và kiểm chứng hợp đồng bằng các ca độc lập |
| Đưa consumer sang tick group muộn để chữa tải | Nhầm lịch mỗi frame với trạng thái công việc | Dữ liệu vẫn chưa có dù Tick chạy sau | Dùng readiness; chỉ dùng tick dependency cho nhu cầu frame thực |
| View kết thúc nhưng callback vẫn ghi UI | Chưa khóa quyền đọc/ghi trước detach | Kết quả cũ lọt vào phiên đóng | Đặt bViewActive=false trước cleanup |
| Bắt buộc Closed phải được đọc sau Destroy | Giả Actor kết thúc vẫn resolve được | Test đòi truy cập khi quyền dùng đã mất | Chấp nhận Unavailable, luôn bỏ Codes cũ |
| Chạy Standalone xong nhận multiplayer đạt | Bỏ qua instance remote và replication | Kết luận vượt bằng chứng | Thiết kế và chạy ca mạng riêng |
| Dùng logger tự khởi tạo khi thiếu dữ liệu | Command ẩn trong query | Công cụ che lỗi và thay lịch thực thi | Getter/Describe chỉ đọc snapshot |
| Tăng counter Ready theo mọi notification | Xem notification là event log đầy đủ | Số phụ thuộc bind sớm/muộn | Phân biệt đọc hiện tại, nhận generation và audit lịch sử |

Không phải mọi dòng false đều là cùng một lỗi. Start false do thiếu nguồn, Complete false do stale và Complete false sau validation lỗi phải được báo bằng trạng thái/bằng chứng phù hợp.

## 13. Bài thực hành độc lập

### Bài 1. Phân loại một báo cáo lỗi

Bạn có ba báo cáo độc lập:

- P: ConfiguredSource chưa được gán, StartObserving trả false.
- Q: Nguồn hợp lệ, active, Preparing gen 7, chưa Complete.
- R: Nguồn Ready gen 7 với ba mã, view mở sau thời điểm Ready nhưng chỉ bind sự kiện, không đọc snapshot.

Với mỗi báo cáo, nêu loại thiếu, trạng thái trình bày nên có và sửa đổi nhỏ nhất. Không dùng Delay, không tạo nguồn mới tùy tiện.

### Bài 2. Tính generation và phân biệt bool

Một nguồn mới đã BeginPlay, Cold gen 1. View đang quan sát. Thực hiện:

1. Begin bộ A, giữ ticket a.
2. Begin bộ B, giữ ticket b.
3. Complete(a).
4. Complete(b).
5. Complete(b) lần nữa.

Tính a, b, phase và Codes sau từng bước. Cho biết bước nào phát thay đổi nguồn và bước nào có thể tăng ReadyApplications. Không cộng các lần Complete bị từ chối vào số kết quả Ready.

### Bài 3. Late subscriber và counter

Nguồn đã Ready gen 12 với WOOD/PAPER. View hiện Stopped. Gọi StartObserving, rồi RefreshView ba lần; sau đó gọi StartObserving một lần nữa.

Ghi phase, ReadyApplications và AcceptedNotifications sau từng nhóm thao tác. Giải thích vì sao hai lần Start không phải bằng chứng nguồn đã chuẩn bị hai kết quả.

### Bài 4. Dữ liệu sai, không phải đang chờ

Nguồn Cold gen 1. Begin mảng `[None, GLASS]` được nhận. Complete với đúng ticket trả false. Sau đó caller thử Complete lại ticket ấy mà không Begin mới.

Nêu phase, diagnostic và khả năng đổi view ở hai lời gọi Complete. Nếu UI chỉ có spinner và không có trạng thái lỗi, mô hình trình bày đang làm mất thông tin nào?

### Bài 5. Rà một bản sửa cleanup

Một lập trình viên đề xuất:

- Trong StopObserving, gọi `ConfiguredSource->OnStateChanged().Clear()`.
- Không reset VisibleCodes vì nguồn vẫn Ready.
- Đợi destructor của view mới gỡ binding để tránh việc mở lại phải đăng ký lại.

Chỉ ra ba vấn đề độc lập và viết lại trách nhiệm cleanup bằng lời. Không cần thêm mã engine ngoài fixture.

### Bài 6. Phản biện kết luận từ log

Một báo cáo ghi:

> “Trên máy tôi, nguồn luôn BeginPlay trước view. Vì thế tôi bỏ snapshot, chỉ phát sự kiện Ready một lần. Tôi cũng chạy hai cửa sổ PIE nên late join đã đạt.”

Nêu ít nhất bốn dữ kiện còn thiếu hoặc suy luận sai. Đề xuất hai ca trong bài có thể phân biệt thiết kế đúng với thiết kế chỉ tình cờ chạy được.

### Bài 7. Hai dependency của một màn hình

Một màn hình cần catalog Ready và personal snapshot cùng SessionId để hiện tiến độ cá nhân. Catalog đã Ready SessionId=9; personal snapshot hiện SessionId=8. Owning player của màn hình đúng, cả hai Actor đều đã BeginPlay.

Hãy định nghĩa SharedReady và SelfReady ở mức yêu cầu. Có nên hiện tiến độ cá nhân của lượt 8 dưới tiêu đề lượt 9 không? Thay đổi nào phải được thiết kế nếu catalog chuyển sang lượt 10?

### Bài 8. Reset nghiệp vụ và vòng đời mới

View đang bind nguồn. Nguồn gọi ResetPreparation trong cùng phiên, sau đó một ca khác nguồn thực sự EndPlay và được tìm thấy lại sau stream-in.

Chỉ ra việc gì mẫu tự xử lý ở ca đầu và việc gì coordinator phải làm ở ca sau. Tại sao tên Actor giống nhau không đủ để bỏ qua bước attach mới?

## 14. Câu hỏi tự kiểm tra

1. Có một Actor pointer hợp lệ đã đủ để dùng dữ liệu ứng dụng chưa?
2. BeginPlay của consumer có phải bảo đảm mọi dependency Ready?
3. Vì sao consumer bind rồi mới đọc snapshot trong mô hình game-thread đồng bộ này?
4. Một notification có tương đương một kết quả nghiệp vụ mới không?
5. Complete trả false có luôn nghĩa snapshot không đổi?
6. Reset generation về 0 có làm retry dễ hơn mà vẫn an toàn không?
7. Tick prerequisite có làm request tải hoặc chuẩn bị hoàn tất không?
8. StopObserving có quyền Clear mọi subscriber ở nguồn không?
9. Vì sao ca Destroy không bắt buộc view đọc được phase Closed?
10. Một log Standalone đúng có chứng minh readiness của client mạng đúng không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** P thiếu cấu hình: InvalidConfiguration, gán đúng nguồn cùng World rồi Start lại. Q chưa commit: WaitingData, cần hoàn tất/từ chối request chứ không thêm Delay. R bỏ lỡ hiện tại: bind rồi đọc snapshot; không chuẩn bị lại chỉ để phát sự kiện.

**Bài 2.**

| Sau bước | Ticket/bool | State |
| --- | --- | --- |
| 1 | a=2, true | Preparing gen 2, rỗng |
| 2 | b=3, true | Preparing gen 3, rỗng |
| 3 | false | Giữ Preparing gen 3 |
| 4 | true | Ready gen 3, WOOD/PAPER |
| 5 | false | Giữ Ready gen 3 |

Bước 1, 2, 4 phát thay đổi; chỉ bước 4 đưa generation Ready mới tới view, Applied từ 0 lên 1. Hai Complete bị từ chối không là hai kết quả mới.

**Bài 3.** Start đầu: Ready, Applied=1, Notices=0. Ba Refresh giữ nguyên. Start lần hai tạo phiên quan sát mới, lại Ready/1/0. Không có Begin mới ở nguồn; counter của phiên đọc không là ledger chuẩn bị.

**Bài 4.** Begin nhận gen 2. Complete đầu false nhưng chuyển Failed/EMPTY_CODE, Codes rỗng và view SourceFailed. Complete lần hai false do không Preparing, không đổi/phát thêm. Spinner duy nhất làm mất phân biệt giữa đang chờ với đã có lỗi cần sửa.

**Bài 5.** Clear phá subscriber khác; ConfiguredSource có thể không là nguồn thực đã bind. Không bỏ Codes làm view đóng vẫn hiện như còn dùng. Đợi destructor quá muộn cho quyền sử dụng gameplay. Cần khóa observing/active, Remove đúng handle ở BoundSource nếu hợp lệ, reset handle/weak và xóa view; mở lại thì bind và đọc hiện tại.

**Bài 6.** Thiếu World/instance; một lịch cục bộ không là bảo đảm; BeginPlay không là data Ready; consumer muộn có thể bỏ lỡ event; hai cửa sổ đồng thời không là late join; delegate native không replicate. Chạy ca B và C/D để phân biệt thiết kế chịu consumer muộn và stale ticket với thiết kế tình cờ đúng.

**Bài 7.** SharedReady dựa catalog hiện hành. SelfReady thêm personal hợp lệ, đúng owning player và SessionId khớp. 9/8 thì không ghép tiến độ cá nhân; hiện phần chung và placeholder. Khi catalog sang 10, tính lại, bỏ cá nhân cũ, chờ personal 10. Hai BeginPlay không làm snapshot cùng lượt; cần harness/ca mạng riêng.

**Bài 8.** Reset trong cùng gameplay giữ subscription, tăng generation và công bố Cold; request mới có thể đưa về Ready. EndPlay xóa delegate, nên coordinator phải xác định nguồn hiện hành và StartObserving lại sau stream-in. Cùng tên không chứng minh cùng instance/World/vòng đời hoặc handle còn bind; ngay cả instance tái dùng cũng không mặc định state ứng dụng hợp lệ.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. **Chưa:** validity không chứng nhận dữ liệu đã chuẩn bị.
2. **Không:** mốc của consumer không thay trạng thái công việc nguồn.
3. **Phục vụ sớm và muộn:** binding nhận về sau, snapshot lấy hiện tại; giới hạn đồng bộ game thread.
4. **Không:** notification còn xảy ra ở Preparing/Failed, và consumer muộn có thể Ready không notification.
5. **Không:** stale giữ state, dữ liệu hiện hành sai lại chuyển Failed.
6. **Không:** tái sử dụng số có thể trùng khóa cũ; mẫu từ chối khi không tăng được.
7. **Không:** prerequisite điều phối tick, không hoàn tất request.
8. **Không:** consumer chỉ sở hữu handle của mình.
9. **Vì không còn resolve được:** bỏ dữ liệu, không cố đọc Actor kết thúc.
10. **Không:** remote có instance/nhịp nhận riêng, cần thiết kế và ca mạng riêng.

</details>

## 16. Checklist nghiệm thu

- [ ] Phân biệt object tồn tại, vào gameplay và data Ready.
- [ ] Constructor không kết nối dịch vụ runtime.
- [ ] Source đúng instance/World, không là CDO hoặc phiên cũ.
- [ ] Bind một handle rồi đọc snapshot hiện tại.
- [ ] Consumer muộn Ready mà không chuẩn bị lại.
- [ ] Rời Ready thì bỏ VisibleCodes cũ.
- [ ] Ticket cũ sau thay yêu cầu/reset bị từ chối.
- [ ] Phân biệt false stale với false chuyển Failed.
- [ ] Refresh không lặp side effect nghiệp vụ.
- [ ] Stop một view không xóa đăng ký của view khác.
- [ ] EndPlay khóa quyền dùng và cleanup, không đợi destructor.
- [ ] Không dereference nguồn đã mất hiệu lực.
- [ ] Không dùng Delay/tick group thay readiness.
- [ ] Ghi World, instance và cấu hình cho log quan sát.
- [ ] Chưa chạy giữ NOT RUN; không nhận Standalone là replication đạt.
- [ ] Phân biệt reset dữ liệu với attach lại qua vòng đời mới.

**Kết luận:** Theo dõi vòng đời để nhận/bỏ trách nhiệm; theo dõi readiness để cho phép sử dụng dữ liệu. Consumer đến muộn vẫn phải đọc được hiện tại, còn kết quả đến trễ phải chứng minh còn thuộc lượt hiện hành.

## 17. Tài liệu tham khảo chính thức

Tình huống triển lãm, state machine và oracle là thiết kế học tập, chưa phải kết quả runtime. Hướng dẫn ghim 5.6; API ghim 5.5 cần đối chiếu header engine thực trước khi build.

1. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): đường khởi tạo và EndPlay.
2. [AActor — UE 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): các mốc của Actor.
3. [HasActorBegunPlay — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/HasActorBegunPlay?application_version=5.5): trạng thái BeginPlay/EndPlay.
4. [Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?application_version=5.6): kiểu binding.
5. [Multicast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6): AddUObject, Remove, Broadcast.
6. [Actor Ticking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): tick group/prerequisite.
7. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): giữ và quan sát.
8. [UWorld::IsGameWorld — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/IsGameWorld?application_version=5.5): kiểm tra game World.
9. [Replicate Actor Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6): phần mạng phải thiết kế riêng.
10. [Replicated Object Execution Order — Epic hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine): trang không ghim phiên bản hiện hiển thị UE 5.9, không chứng nhận fixture đã build/chạy mạng.

