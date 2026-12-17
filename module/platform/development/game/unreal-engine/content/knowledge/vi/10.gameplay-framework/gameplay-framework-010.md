# Xây luật hoàn thành màn giải đố với mục tiêu độc lập với giao diện

> **Trọng tâm bài học:** Một màn giải đố đã hoàn thành vì luật của màn được thỏa mãn, không phải vì widget vừa chạy hiệu ứng “thành công”. **Nguyên tắc cốt lõi:** Tách nơi tiếp nhận mục tiêu, nơi quyết định kết quả và nơi trình bày để màn vẫn có kết quả đúng khi bảng tiến độ chưa mở, đã đóng hoặc được thay bằng một giao diện khác.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Viết điều kiện hoàn thành dựa trên tập ID mục tiêu, không dựa trên số widget đang hiển thị.
2. Thiết kế thao tác nhận mục tiêu lặp mà không tăng tiến độ hoặc phát sinh lần hoàn thành thứ hai.
3. Phân biệt mã lượt, phiên bản snapshot và số lần chuyển sang trạng thái hoàn thành.
4. Gắn một lớp luật native với Actor tiếp nhận lệnh, đồng thời chỉ công bố bản sao dữ liệu cho bên đọc.
5. Đăng ký, đọc dữ liệu hiện tại và gỡ đăng ký của một bên quan sát mà không đổi luật.
6. Lập kiểm chứng logic không tạo UI và kiểm chứng tích hợp có UI như hai loại bằng chứng khác nhau.

## 1. Bài toán: ba dấu xác nhận trong phòng triển lãm

Trong chương **Gameplay Framework** của module Unreal Engine với Blueprint và C++, ta làm một màn giải đố của bảo tàng ảo. Người xem cần hoàn tất ba trạm: `LIGHT`, `SOUND` và `PATTERN`. Một bảng tiến độ có thể vẽ danh sách, bảng khác chỉ vẽ số; cả hai không có quyền quyết định kết quả.

**Mốc thiết kế:** dự án C++ thử nghiệm UE 5.6, module `GalleryPuzzleLab`, chế độ **Standalone**. Mã chưa được build, chạy PIE hoặc chạy Automation trong một phiên Unreal thực tế. Các bảng oracle là kết quả kỳ vọng cần kiểm chứng. Không có hệ thống mạng, lưu game, thanh toán hay phần thưởng giá trị thật trong ca.

Đầu vào trạm được giả lập bằng driver. Trong sản phẩm, trạm còn phải chứng minh điều kiện giải đố của chính nó; gửi một ID không tự chứng minh thao tác hợp lệ.

Thiết kế “trạm tìm widget → widget cộng đếm → animation báo thắng” lệ thuộc vào thời điểm widget tồn tại. Dựng lại widget có thể mất biến; phát trùng có thể cộng dư; thay bố cục có thể đổi mẫu số. Chuyển graph ấy sang C++ mà vẫn để UI giữ quyền không sửa được ranh giới.

| Vai trò | Trách nhiệm trong fixture |
| --- | --- |
| Model native | Giữ tập ID, kiểm tra lệnh và quyết định Phase; không biết World hoặc UI |
| Host Actor | Kiểm tra bối cảnh gọi, gọi model rồi công bố snapshot |
| Observer Actor | Bind, đọc hiện trạng, giữ cache và Detach; không ghi mục tiêu |
| Widget/driver | Widget trình bày; driver chỉ cung cấp đầu vào thử nghiệm |

Host Actor là adapter của bài, không phải mô hình multiplayer hoàn chỉnh. Khi mở rộng, cần đặt quyền xét luật tại phía authority và công bố dữ liệu phù hợp cho client; GameMode không có instance trên remote client. [Game Mode and Game State — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6)

Host cố ý từ chối NetMode ngoài Standalone. Không bỏ guard rồi coi snapshot đã được replicate.

## 2. Hợp đồng dữ liệu và chuyển trạng thái

Mỗi lượt chốt một tập bắt buộc từ 1–16 ID khác nhau, không chứa NAME_None. Thứ tự nhận không quan trọng. Tập rỗng bị từ chối, không được hiểu là hoàn thành tức thì; đây là chính sách của fixture.

| Trường snapshot | Ý nghĩa |
| --- | --- |
| RunId | Tăng sau mỗi Start hợp lệ, phân biệt lệnh lượt cũ |
| Revision | Tăng sau mỗi thay đổi trong lượt hiện tại |
| Phase | Dormant, Active, Completed hoặc Aborted |
| RequiredCount | Số ID của tập đã chốt |
| AcceptedCount | Số ID khác nhau đã nhận |
| CompletionTransitions | Số lần chuyển sang Completed trong lượt; chỉ 0 hoặc 1 |

Chưa có lượt: RunId=0/Revision=0. Start đầu thành công: Run1/Rev1. Ba ID hợp lệ cho Rev2, Rev3 rồi Rev4/Completed. Không có revision riêng chờ animation.

| Trạng thái trước | Lệnh hợp lệ | Trạng thái sau |
| --- | --- | --- |
| Dormant/Completed/Aborted | Start cấu hình đúng | Active, RunId mới, Rev1, tiến độ 0 |
| Active | Accept đúng lượt/ID chưa nhận | Active hoặc Completed nếu đủ tập |
| Active | Abort đúng lượt | Aborted, revision tăng |
| Active | Start | Từ chối, không thay lượt |
| Completed/Aborted | Accept/Abort | Từ chối, không mở lại |

Mọi lệnh model trả false giữ nguyên snapshot. Accept kiểm theo thứ tự: đúng RunId khác 0 → Active → thuộc Required → chưa Accepted. Vì vậy gửi lại trạm cuối sau Completed trả NOT_ACTIVE, không phải ALREADY_ACCEPTED.

Idempotent ở đây nghĩa là lặp báo cáo không tăng tác động nghiệp vụ, không đòi cùng bool: lần đầu true, lần lặp false nhưng không tăng count/revision. API muốn trả “đã xử lý” cho lần lặp cần loại kết quả khác.

Model quyết định Completed trước notification, không chờ listener đồng ý. CompletionTransitions là bộ đếm kiểm chứng, không là cơ chế cấp thưởng hoặc thực hiện IO “đúng một lần”. Các side effect mở cửa, lưu kết quả hay chuyển màn cần hợp đồng riêng.

## 3. Luồng luật và luồng trình bày

```mermaid
flowchart TD
    A["Driver hoặc trạm gửi RunId và ObjectiveId"] --> B{"Host còn nhận lệnh và đúng Standalone"}
    B -->|Không| R["Trả lỗi, không sửa model"]
    B -->|Có| C{"Không đang công bố callback"}
    C -->|Không| R
    C -->|Có| D{"Đúng lượt và Active"}
    D -->|Không| R
    D -->|Có| E{"ID bắt buộc và chưa nhận"}
    E -->|Không| R
    E -->|Có| F["Thêm ID vào tập đã nhận"]
    F --> G{"Đã đủ tập"}
    G -->|Chưa| H["Giữ Active"]
    G -->|Đủ| I["Completed và tăng một chuyển hoàn thành"]
    H --> J["Lấy snapshot sau commit"]
    I --> J
    J --> K["Công bố thông báo đọc"]
    K --> L["Observer cập nhật cache nếu còn gắn đúng nguồn"]
    L --> M["Widget dựng lại cách trình bày"]
    J --> N["Không có observer: kết quả vẫn tồn tại"]
```

Sơ đồ không đặt mũi tên từ animation quay về quyết định Completed. Một animation có thể tiếp tục chạy sau khi luật đã Completed, hoặc bị bỏ qua khi người chơi đóng menu. Cả hai không thay điều kiện của màn.

Thông báo là tín hiệu “hãy nhìn trạng thái mới”, không phải lịch sử bền vững. Observer gắn muộn cần đọc snapshot hiện tại sau khi bind. Nếu chỉ chờ một event đã xảy ra, giao diện mở sau khi thắng có thể đứng ở 0 dù nguồn đã Completed.

## 4. Chuẩn bị project và danh mục artifact

Dùng project C++ Blank thử nghiệm. Các tệp thuộc module `GalleryPuzzleLab`; đổi `GALLERYPUZZLELAB_API` nếu tên module thực khác. Giữ generated include là include cuối của header có reflection.

```text
Source/GalleryPuzzleLab/
  GalleryPuzzleLab.Build.cs
  Public/GalleryPuzzleModel.h
  Private/GalleryPuzzleModel.cpp
  Public/GalleryPuzzleHost.h
  Private/GalleryPuzzleHost.cpp
  Public/GalleryPuzzleObserver.h
  Private/GalleryPuzzleObserver.cpp
  Private/Tests/GalleryPuzzleModelTest.cpp
```

Đây là bảy tệp code của fixture, ngoài tệp module vốn có. Không thay entry point của project. Với module thử nghiệm hiện có, các dependency công khai dùng trong bài là:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Không cần dependency UMG để build bộ luật, host, observer hoặc test model. Phần widget tùy chọn ở cuối dùng Blueprint của project; nếu viết widget C++ riêng thì dependency của widget phải được cấu hình riêng.

Các thao tác host/observer trong bài chỉ được gọi đồng bộ trên game thread. Guard ở adapter giúp báo sai bối cảnh, không biến API thành thread-safe. Không gọi GetSnapshot từ background thread rồi suy rằng vì nó là const nên mọi truy cập UObject đều an toàn.

## 5. Sản phẩm mẫu: luật mục tiêu không phụ thuộc giao diện

### 5.1. GalleryPuzzleModel.h

Model không kế thừa UObject và không giữ con trỏ tới World, Actor hoặc UI. Nó vẫn dùng kiểu dữ liệu của Unreal Core, vì vậy “không UI” không có nghĩa đây là thư viện C++ chuẩn có thể build ngoài Unreal mà không cần điều chỉnh.

```cpp
#pragma once

#include "CoreMinimal.h"

enum class EGalleryRulePhase : uint8
{
    Dormant,
    Active,
    Completed,
    Aborted
};

struct FGalleryRuleSnapshot
{
    int32 RunId = 0;
    int32 Revision = 0;
    EGalleryRulePhase Phase = EGalleryRulePhase::Dormant;
    int32 RequiredCount = 0;
    int32 AcceptedCount = 0;
    int32 CompletionTransitions = 0;
};

class GALLERYPUZZLELAB_API FGalleryPuzzleModel final
{
public:
    bool TryStart(
        const TArray<FName>& RequiredIds,
        FString& OutError);

    bool TryAccept(
        int32 ExpectedRunId,
        FName ObjectiveId,
        FString& OutError);

    bool TryAbort(
        int32 ExpectedRunId,
        FString& OutError);

    FGalleryRuleSnapshot Read() const;

private:
    int32 RunId = 0;
    int32 Revision = 0;
    EGalleryRulePhase Phase = EGalleryRulePhase::Dormant;

    TSet<FName> Required;
    TSet<FName> Accepted;

    int32 CompletionTransitions = 0;
};
```

Không trả tham chiếu mutable tới hai set. Getter chỉ tạo một snapshot theo giá trị, nên bên đọc không thể chèn `LIGHT` bằng cách sửa một mảng public. Model cũng không cho sửa RequiredCount riêng: số đó được suy ra từ tập cấu hình đã chốt.

### 5.2. GalleryPuzzleModel.cpp

```cpp
#include "GalleryPuzzleModel.h"

bool FGalleryPuzzleModel::TryStart(
    const TArray<FName>& RequiredIds,
    FString& OutError)
{
    OutError.Reset();

    if (Phase == EGalleryRulePhase::Active)
    {
        OutError = TEXT("RUN_ALREADY_ACTIVE");
        return false;
    }

    if (RequiredIds.Num() < 1 || RequiredIds.Num() > 16)
    {
        OutError = TEXT("INVALID_REQUIRED_COUNT");
        return false;
    }

    TSet<FName> CandidateRequired;

    for (const FName Id : RequiredIds)
    {
        if (Id.IsNone())
        {
            OutError = TEXT("EMPTY_OBJECTIVE_ID");
            return false;
        }

        if (CandidateRequired.Contains(Id))
        {
            OutError = TEXT("DUPLICATE_REQUIRED_ID");
            return false;
        }

        CandidateRequired.Add(Id);
    }

    if (RunId == MAX_int32)
    {
        OutError = TEXT("RUN_ID_EXHAUSTED");
        return false;
    }

    // Commit starts here. Earlier rejection did not touch state.
    Required = MoveTemp(CandidateRequired);
    Accepted.Reset();

    ++RunId;
    Revision = 1;
    CompletionTransitions = 0;
    Phase = EGalleryRulePhase::Active;
    return true;
}

bool FGalleryPuzzleModel::TryAccept(
    int32 ExpectedRunId,
    FName ObjectiveId,
    FString& OutError)
{
    OutError.Reset();

    if (RunId == 0 || ExpectedRunId != RunId)
    {
        OutError = TEXT("WRONG_RUN");
        return false;
    }

    if (Phase != EGalleryRulePhase::Active)
    {
        OutError = TEXT("NOT_ACTIVE");
        return false;
    }

    if (!Required.Contains(ObjectiveId))
    {
        OutError = TEXT("UNKNOWN_OBJECTIVE");
        return false;
    }

    if (Accepted.Contains(ObjectiveId))
    {
        OutError = TEXT("ALREADY_ACCEPTED");
        return false;
    }

    Accepted.Add(ObjectiveId);
    ++Revision;

    if (Accepted.Num() == Required.Num())
    {
        Phase = EGalleryRulePhase::Completed;
        ++CompletionTransitions;
    }

    return true;
}

bool FGalleryPuzzleModel::TryAbort(
    int32 ExpectedRunId,
    FString& OutError)
{
    OutError.Reset();

    if (RunId == 0 || ExpectedRunId != RunId)
    {
        OutError = TEXT("WRONG_RUN");
        return false;
    }

    if (Phase != EGalleryRulePhase::Active)
    {
        OutError = TEXT("NOT_ACTIVE");
        return false;
    }

    Phase = EGalleryRulePhase::Aborted;
    ++Revision;
    return true;
}

FGalleryRuleSnapshot FGalleryPuzzleModel::Read() const
{
    FGalleryRuleSnapshot Result;
    Result.RunId = RunId;
    Result.Revision = Revision;
    Result.Phase = Phase;
    Result.RequiredCount = Required.Num();
    Result.AcceptedCount = Accepted.Num();
    Result.CompletionTransitions = CompletionTransitions;
    return Result;
}
```

### 5.3. Đọc bất biến từ mã

Chỉ Accept khi Active mới thêm ID chưa nhận. Lần đủ tập chuyển Completed; lệnh sau bị NOT_ACTIVE nên không tăng CompletionTransitions lần hai. Revision có cận nhỏ trong một lượt vì tối đa 16 ID và một Abort; RunId qua nhiều lượt có guard riêng.

ID như LIGHT là khóa của đặc tả, không là nhãn dịch hoặc chỉ số ô UI. Dùng token ASCII nhất quán, không phân biệt ID chỉ bằng hoa/thường. Required không đổi giữa lượt; đổi tập cần Start lượt mới và RunId mới. Đây là lập luận từ source, chưa là kết quả build/run.

## 6. Host Actor: nhận lệnh trước, công bố sau

### 6.1. GalleryPuzzleHost.h

Snapshot phản chiếu là kiểu khác với snapshot native. Việc chuyển đổi có chủ đích ngăn lớp luật phải biết UHT, widget hoặc enum trình bày. Đây không phải cơ chế giấu dữ liệu bảo mật; nó là ranh giới phụ thuộc của ca học tập.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryPuzzleModel.h"
#include "GalleryPuzzleHost.generated.h"

UENUM(BlueprintType)
enum class EGalleryPuzzlePhase : uint8
{
    Dormant,
    Active,
    Completed,
    Aborted
};

USTRUCT(BlueprintType)
struct FGalleryPuzzleSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    int32 RunId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    int32 Revision = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    EGalleryPuzzlePhase Phase = EGalleryPuzzlePhase::Dormant;

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    int32 RequiredCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    int32 AcceptedCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Puzzle")
    int32 CompletionTransitions = 0;
};

DECLARE_MULTICAST_DELEGATE_OneParam(
    FGalleryPuzzleChanged,
    const FGalleryPuzzleSnapshot&);

UCLASS()
class GALLERYPUZZLELAB_API AGalleryPuzzleHost final : public AActor
{
    GENERATED_BODY()

public:
    AGalleryPuzzleHost();

    UFUNCTION(BlueprintCallable, Category = "Puzzle")
    bool StartPuzzle(
        const TArray<FName>& RequiredIds,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Puzzle")
    bool AcceptObjective(
        int32 ExpectedRunId,
        FName ObjectiveId,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Puzzle")
    bool AbortPuzzle(
        int32 ExpectedRunId,
        FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Puzzle")
    FGalleryPuzzleSnapshot GetSnapshot() const;

    UFUNCTION(BlueprintPure, Category = "Puzzle")
    bool IsAvailable() const;

    FDelegateHandle Subscribe(
        const FGalleryPuzzleChanged::FDelegate& Listener);

    void Unsubscribe(FDelegateHandle Handle);

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CanIssue(FString& OutError) const;
    void PublishCommittedSnapshot();

    FGalleryPuzzleModel Model;
    FGalleryPuzzleChanged Changed;

    bool bAcceptingCommands = false;
    bool bPublishing = false;
};
```

`Changed` là private. Bên ngoài chỉ được đăng ký hoặc gỡ đăng ký; không có getter trả đối tượng multicast có thể Broadcast. Lớp core không phụ thuộc vào delegate. Thay cách thông báo không làm đổi thuật toán quyết định tập đã đủ.

Đây là delegate native cho các thành phần C++ của fixture, không phải dynamic delegate xuất trực tiếp sang Blueprint. Epic phân biệt delegate native với dynamic delegate hỗ trợ reflection; API binding không thể đổi tên tùy ý giữa hai loại. [Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?application_version=5.6), [Dynamic Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/dynamic-delegates-in-unreal-engine?application_version=5.6)

### 6.2. GalleryPuzzleHost.cpp

```cpp
#include "GalleryPuzzleHost.h"

#include "Engine/World.h"

AGalleryPuzzleHost::AGalleryPuzzleHost()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;
}

void AGalleryPuzzleHost::BeginPlay()
{
    Super::BeginPlay();
    bAcceptingCommands = true;
}

void AGalleryPuzzleHost::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    // Closing the adapter is not a new gameplay completion.
    bAcceptingCommands = false;
    Super::EndPlay(EndPlayReason);
}

bool AGalleryPuzzleHost::IsAvailable() const
{
    const UWorld* World = GetWorld();

    return bAcceptingCommands
        && IsValid(this)
        && World != nullptr
        && World->GetNetMode() == NM_Standalone
        && HasAuthority();
}

bool AGalleryPuzzleHost::CanIssue(FString& OutError) const
{
    if (!IsInGameThread())
    {
        OutError = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    if (!IsAvailable())
    {
        OutError = TEXT("HOST_UNAVAILABLE_OR_UNSUPPORTED");
        return false;
    }

    if (bPublishing)
    {
        OutError = TEXT("PUBLISH_IN_PROGRESS");
        return false;
    }

    return true;
}

FGalleryPuzzleSnapshot AGalleryPuzzleHost::GetSnapshot() const
{
    const FGalleryRuleSnapshot Raw = Model.Read();

    FGalleryPuzzleSnapshot Result;
    Result.RunId = Raw.RunId;
    Result.Revision = Raw.Revision;
    Result.RequiredCount = Raw.RequiredCount;
    Result.AcceptedCount = Raw.AcceptedCount;
    Result.CompletionTransitions = Raw.CompletionTransitions;

    switch (Raw.Phase)
    {
    case EGalleryRulePhase::Active:
        Result.Phase = EGalleryPuzzlePhase::Active;
        break;

    case EGalleryRulePhase::Completed:
        Result.Phase = EGalleryPuzzlePhase::Completed;
        break;

    case EGalleryRulePhase::Aborted:
        Result.Phase = EGalleryPuzzlePhase::Aborted;
        break;

    case EGalleryRulePhase::Dormant:
    default:
        Result.Phase = EGalleryPuzzlePhase::Dormant;
        break;
    }

    return Result;
}

bool AGalleryPuzzleHost::StartPuzzle(
    const TArray<FName>& RequiredIds,
    FString& OutError)
{
    OutError.Reset();

    if (!CanIssue(OutError))
    {
        return false;
    }

    if (!Model.TryStart(RequiredIds, OutError))
    {
        return false;
    }

    PublishCommittedSnapshot();
    return true;
}

bool AGalleryPuzzleHost::AcceptObjective(
    int32 ExpectedRunId,
    FName ObjectiveId,
    FString& OutError)
{
    OutError.Reset();

    if (!CanIssue(OutError))
    {
        return false;
    }

    if (!Model.TryAccept(ExpectedRunId, ObjectiveId, OutError))
    {
        return false;
    }

    PublishCommittedSnapshot();
    return true;
}

bool AGalleryPuzzleHost::AbortPuzzle(
    int32 ExpectedRunId,
    FString& OutError)
{
    OutError.Reset();

    if (!CanIssue(OutError))
    {
        return false;
    }

    if (!Model.TryAbort(ExpectedRunId, OutError))
    {
        return false;
    }

    PublishCommittedSnapshot();
    return true;
}

FDelegateHandle AGalleryPuzzleHost::Subscribe(
    const FGalleryPuzzleChanged::FDelegate& Listener)
{
    if (!IsInGameThread()
        || !IsAvailable()
        || bPublishing
        || !Listener.IsBound())
    {
        return FDelegateHandle();
    }

    return Changed.Add(Listener);
}

void AGalleryPuzzleHost::Unsubscribe(FDelegateHandle Handle)
{
    if (Handle.IsValid())
    {
        Changed.Remove(Handle);
    }
}

void AGalleryPuzzleHost::PublishCommittedSnapshot()
{
    const FGalleryPuzzleSnapshot Snapshot = GetSnapshot();

    // Listeners in this fixture only read/copy the snapshot.
    // Nested mutation requests are rejected by CanIssue.
    bPublishing = true;
    Changed.Broadcast(Snapshot);
    bPublishing = false;
}
```

### 6.3. Giới hạn của đường ghi và callback

Snapshot là bản sao: sửa AcceptedCount trên biến widget không sửa model. Tuy vậy, BlueprintCallable không xác thực một trạm thật. Driver của bài là caller được kiểm soát; sản phẩm cần kiểm chứng tương tác phía authority. Bỏ guard Standalone không tự tạo replication cho host.

Publish diễn ra sau commit nên listener đọc được snapshot nhất quán của lần thay đổi ấy. Lệnh ghi lồng trong callback bị PUBLISH_IN_PROGRESS, không được đưa vào queue. Mọi listener của fixture chỉ đọc/copy; không hủy host, đổi World hoặc tự gọi GC trong Broadcast.

Không dựa thứ tự listener để xét thắng. Broadcast không có listener là bình thường; multicast không bảo đảm thứ tự callback. [Multi-cast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6)

## 7. Observer: lifecycle của đăng ký khác lifecycle của lượt

### 7.1. GalleryPuzzleObserver.h

Observer không có phương thức nhận mục tiêu. Nó chỉ có Attach, Detach và TryRead. Cache là bản sao giá trị; nguồn được quan sát bằng weak reference và một handle đăng ký thuộc đúng publisher.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryPuzzleHost.h"
#include "GalleryPuzzleObserver.generated.h"

UCLASS()
class GALLERYPUZZLELAB_API AGalleryPuzzleObserver final : public AActor
{
    GENERATED_BODY()

public:
    AGalleryPuzzleObserver();

    UFUNCTION(BlueprintCallable, Category = "Puzzle")
    bool AttachToHost(
        AGalleryPuzzleHost* Candidate,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Puzzle")
    void DetachFromHost();

    UFUNCTION(BlueprintPure, Category = "Puzzle")
    bool TryRead(FGalleryPuzzleSnapshot& OutSnapshot) const;

    UFUNCTION(BlueprintPure, Category = "Puzzle")
    int32 GetNotificationCount() const
    {
        return NotificationCount;
    }

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    void HandleChanged(const FGalleryPuzzleSnapshot& Snapshot);

    TWeakObjectPtr<AGalleryPuzzleHost> Source;
    FDelegateHandle Subscription;

    FGalleryPuzzleSnapshot CachedSnapshot;
    int32 NotificationCount = 0;
    bool bHasSnapshot = false;
    bool bOpenForObservation = false;
};
```

### 7.2. GalleryPuzzleObserver.cpp

```cpp
#include "GalleryPuzzleObserver.h"

AGalleryPuzzleObserver::AGalleryPuzzleObserver()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryPuzzleObserver::BeginPlay()
{
    Super::BeginPlay();
    bOpenForObservation = true;
}

void AGalleryPuzzleObserver::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bOpenForObservation = false;
    DetachFromHost();
    Super::EndPlay(EndPlayReason);
}

bool AGalleryPuzzleObserver::AttachToHost(
    AGalleryPuzzleHost* Candidate,
    FString& OutError)
{
    OutError.Reset();

    if (!IsInGameThread()
        || !bOpenForObservation
        || !IsValid(Candidate)
        || Candidate->GetWorld() != GetWorld()
        || !Candidate->IsAvailable())
    {
        OutError = TEXT("INVALID_OBSERVATION_SOURCE");
        return false;
    }

    if (Source.Get() == Candidate && Subscription.IsValid())
    {
        CachedSnapshot = Candidate->GetSnapshot();
        bHasSnapshot = true;
        return true;
    }

    const FDelegateHandle NewSubscription =
        Candidate->Subscribe(
            FGalleryPuzzleChanged::FDelegate::CreateUObject(
                this,
                &AGalleryPuzzleObserver::HandleChanged));

    if (!NewSubscription.IsValid())
    {
        OutError = TEXT("SUBSCRIPTION_REJECTED");
        return false;
    }

    // The new registration exists before the old source is released.
    // These calls do not publish callbacks in this fixture.
    DetachFromHost();

    Source = Candidate;
    Subscription = NewSubscription;
    NotificationCount = 0;

    // Bind first, then take current state. No UI event replay is needed.
    CachedSnapshot = Candidate->GetSnapshot();
    bHasSnapshot = true;
    return true;
}

void AGalleryPuzzleObserver::DetachFromHost()
{
    if (AGalleryPuzzleHost* Host = Source.Get())
    {
        Host->Unsubscribe(Subscription);
    }

    Subscription.Reset();
    Source.Reset();
    CachedSnapshot = FGalleryPuzzleSnapshot();
    NotificationCount = 0;
    bHasSnapshot = false;
}

void AGalleryPuzzleObserver::HandleChanged(
    const FGalleryPuzzleSnapshot& Snapshot)
{
    const AGalleryPuzzleHost* Host = Source.Get();

    if (!bOpenForObservation
        || !IsValid(Host)
        || !Host->IsAvailable()
        || Host->GetWorld() != GetWorld())
    {
        return;
    }

    CachedSnapshot = Snapshot;
    bHasSnapshot = true;

    if (NotificationCount < MAX_int32)
    {
        ++NotificationCount;
    }
}

bool AGalleryPuzzleObserver::TryRead(
    FGalleryPuzzleSnapshot& OutSnapshot) const
{
    OutSnapshot = FGalleryPuzzleSnapshot();

    const AGalleryPuzzleHost* Host = Source.Get();

    if (!bOpenForObservation
        || !bHasSnapshot
        || !Subscription.IsValid()
        || !IsValid(Host)
        || !Host->IsAvailable()
        || Host->GetWorld() != GetWorld())
    {
        return false;
    }

    OutSnapshot = CachedSnapshot;
    return true;
}
```

### 7.3. Gắn muộn, gắn lặp và đóng bảng

Bind rồi đọc hiện trạng giúp bảng gắn sau khi thắng thấy Completed mà không phát lại mục tiêu. NotificationCount vẫn 0 vì đọc ban đầu không giả làm event.

Attach cùng nguồn/handle chỉ làm mới cache, không Add lần nữa. Đổi nguồn chỉ bỏ binding cũ sau khi đăng ký mới thành công. Detach và EndPlay của observer không gọi Abort; chúng chỉ gỡ đúng handle trên đúng publisher rồi xóa cache.

Weak không thay việc gỡ đăng ký khi bảng đã đóng mà Actor còn sống. Không Clear toàn bộ multicast vì sẽ ảnh hưởng bảng khác. Cleanup ở EndPlay tách việc rời gameplay khỏi thu hồi bộ nhớ. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

TryRead reset output trước; false nghĩa caller không được dùng snapshot cũ như nguồn hiện hành. Host rời World không có nghĩa model đã quay từ Completed về Active, mà phiên quan sát không còn dùng được.

### 7.4. Widget tùy chọn

WBP_PuzzleProgress nhận observer đúng World qua biến Expose on Spawn, không lấy Actor đầu tiên trong danh sách. RefreshView gọi TryRead:

- false: hiện no-data và ẩn kết quả của lượt trước;
- RunId=0: hiện chưa bắt đầu;
- Active: dựng AcceptedCount/RequiredCount;
- Completed: hiện hoàn thành từ Phase;
- Aborted: hiện lượt đã dừng, không dùng banner thắng.

Mỗi lần refresh dựng lại từ snapshot, không cộng biến đếm UI. Gọi ngay khi mở; nếu dùng timer UI thì dọn timer khi ngừng sử dụng. Bộ code không cung cấp timer widget hoặc dynamic callback. Có thể bỏ toàn bộ widget mà vẫn chạy host/test; polling để vẽ không phải polling để quyết định luật.

## 8. Kiểm chứng model mà không tạo widget

### 8.1. GalleryPuzzleModelTest.cpp

Simple Automation Test của Epic được khai báo bằng macro và đặt theo quy ước trong Private/Tests. Nó không phải UObject có lifecycle widget. Bài dùng test để gọi đúng model đã được host sử dụng, không viết một phép cộng khác trong test rồi nhận đó là kiểm chứng luật. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

```cpp
#include "GalleryPuzzleModel.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryPuzzleModelTest,
    "GalleryPuzzle.Rules.UIIndependentCompletion",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryPuzzleModelTest::RunTest(const FString& Parameters)
{
    (void)Parameters;
    bool bAll = true;
    FString Error;
    const TArray<FName> Required = {
        FName(TEXT("LIGHT")), FName(TEXT("SOUND")),
        FName(TEXT("PATTERN"))
    };

    auto Expect = [this](
        const TCHAR* Label,
        const FGalleryRuleSnapshot& A,
        const FGalleryRuleSnapshot& B)
    {
        return TestTrue(Label,
            A.RunId == B.RunId
            && A.Revision == B.Revision
            && A.Phase == B.Phase
            && A.RequiredCount == B.RequiredCount
            && A.AcceptedCount == B.AcceptedCount
            && A.CompletionTransitions == B.CompletionTransitions);
    };

    FGalleryPuzzleModel Model;
    bAll &= Expect(TEXT("Initial"), Model.Read(),
        {0, 0, EGalleryRulePhase::Dormant, 0, 0, 0});

    if (!TestTrue(TEXT("Start"), Model.TryStart(Required, Error)))
    {
        return false;
    }
    bAll &= Expect(TEXT("Started"), Model.Read(),
        {1, 1, EGalleryRulePhase::Active, 3, 0, 0});

    bAll &= TestTrue(TEXT("LIGHT"),
        Model.TryAccept(1, FName(TEXT("LIGHT")), Error));
    bAll &= TestFalse(TEXT("Duplicate"),
        Model.TryAccept(1, FName(TEXT("LIGHT")), Error));
    bAll &= TestEqual(TEXT("Duplicate reason"),
        Error, FString(TEXT("ALREADY_ACCEPTED")));
    bAll &= Expect(TEXT("Duplicate unchanged"), Model.Read(),
        {1, 2, EGalleryRulePhase::Active, 3, 1, 0});

    bAll &= TestFalse(TEXT("Unknown"),
        Model.TryAccept(1, FName(TEXT("DOOR")), Error));
    bAll &= TestEqual(TEXT("Unknown reason"),
        Error, FString(TEXT("UNKNOWN_OBJECTIVE")));
    bAll &= TestTrue(TEXT("SOUND"),
        Model.TryAccept(1, FName(TEXT("SOUND")), Error));
    bAll &= TestTrue(TEXT("PATTERN"),
        Model.TryAccept(1, FName(TEXT("PATTERN")), Error));
    bAll &= Expect(TEXT("Complete without UI"), Model.Read(),
        {1, 4, EGalleryRulePhase::Completed, 3, 3, 1});

    bAll &= TestFalse(TEXT("Terminal repeat"),
        Model.TryAccept(1, FName(TEXT("PATTERN")), Error));
    bAll &= TestEqual(TEXT("Terminal reason"),
        Error, FString(TEXT("NOT_ACTIVE")));
    bAll &= Expect(TEXT("No second completion"), Model.Read(),
        {1, 4, EGalleryRulePhase::Completed, 3, 3, 1});

    const TArray<FName> Empty;
    bAll &= TestFalse(TEXT("Invalid next setup"),
        Model.TryStart(Empty, Error));
    bAll &= Expect(TEXT("Old result retained"), Model.Read(),
        {1, 4, EGalleryRulePhase::Completed, 3, 3, 1});

    if (!TestTrue(TEXT("Run 2"), Model.TryStart(Required, Error)))
    {
        return false;
    }
    bAll &= TestFalse(TEXT("Old run"),
        Model.TryAccept(1, FName(TEXT("LIGHT")), Error));
    bAll &= TestEqual(TEXT("Old run reason"),
        Error, FString(TEXT("WRONG_RUN")));
    bAll &= TestFalse(TEXT("Start while active"),
        Model.TryStart(Required, Error));
    bAll &= Expect(TEXT("Run 2 unchanged"), Model.Read(),
        {2, 1, EGalleryRulePhase::Active, 3, 0, 0});
    bAll &= TestTrue(TEXT("Abort"), Model.TryAbort(2, Error));
    bAll &= Expect(TEXT("Aborted"), Model.Read(),
        {2, 2, EGalleryRulePhase::Aborted, 3, 0, 0});
    bAll &= TestFalse(TEXT("Accept after abort"),
        Model.TryAccept(2, FName(TEXT("LIGHT")), Error));

    FGalleryPuzzleModel ConfigModel;
    const TArray<FName> Duplicated = {
        FName(TEXT("LIGHT")), FName(TEXT("LIGHT"))
    };
    bAll &= TestFalse(TEXT("Duplicate config"),
        ConfigModel.TryStart(Duplicated, Error));
    bAll &= TestEqual(TEXT("Config reason"),
        Error, FString(TEXT("DUPLICATE_REQUIRED_ID")));
    const TArray<FName> WithNone = { NAME_None };
    bAll &= TestFalse(TEXT("None config"),
        ConfigModel.TryStart(WithNone, Error));
    bAll &= Expect(TEXT("Bad config unchanged"), ConfigModel.Read(),
        {0, 0, EGalleryRulePhase::Dormant, 0, 0, 0});

    const TArray<FName> Single = { FName(TEXT("LIGHT")) };
    bAll &= TestTrue(TEXT("Single setup"),
        ConfigModel.TryStart(Single, Error));
    bAll &= TestTrue(TEXT("Single accept"),
        ConfigModel.TryAccept(1, FName(TEXT("LIGHT")), Error));
    bAll &= Expect(TEXT("Single complete"), ConfigModel.Read(),
        {1, 2, EGalleryRulePhase::Completed, 1, 1, 1});
    return bAll;
}
#endif
```

### 8.2. Phạm vi của kết quả test

Test gọi đúng model host sử dụng; không CreateWidget, spawn observer hoặc tạo Level để tính kết quả. Nếu được build và chạy đạt, nó chứng minh logic đủ tập không cần UI. Nó không chứng minh input, reflection, observer cleanup hay widget đúng; một header sai vẫn có thể chặn module build trước khi test được đăng ký.

**Không UI không đồng nghĩa đã chạy headless.** Test dùng EditorContext và cần Unreal Automation. Muốn báo dedicated server, CI, không renderer hoặc packaged phải có target/runner và log riêng. Automation vẫn phụ thuộc hệ thống Unreal. [Automation Test Framework — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine?application_version=5.6)

Sau build, tìm đúng `GalleryPuzzle.Rules.UIIndependentCompletion` trong công cụ Automation của engine thực tế. Không thấy tên thì kiểm tra module/configuration/đăng ký, chưa phải lỗi luật. Lưu engine patch/build, target, assertion và lỗi đầu tiên; mọi cổng ở đây vẫn **NOT RUN**. Ảnh tên test không chứng minh nó đã chạy.

Mỗi lượt test dựng model mới, không sửa file/asset, không cần save, GC toàn cục hoặc delay. Helper Expect so cả sáu trường; khi lệch, đọc snapshot thực để xác định trường đầu tiên sai, không chỉ chụp một kết quả tổng.

## 9. Tích hợp Level: driver là đầu vào thử, không phải luật

### 9.1. Dựng ca tối thiểu

1. Tích hợp bảy tệp cùng dependency vào module thử nghiệm, sửa export macro nếu cần và build trước.
2. Tạo map `L_GalleryPuzzleRules`. Đặt đúng một AGalleryPuzzleHost và hai AGalleryPuzzleObserver, đặt nhãn Outliner là Host, BoardA, BoardB.
3. Không cần mesh, collision trigger hoặc widget để thử luật. Có thể dùng camera mặc định của project để nhìn khi PIE, nhưng camera không là đầu vào của model.
4. Trong Level Blueprint tạo tham chiếu trực tiếp tới ba Actor đã đặt. Không tìm và lấy phần tử đầu từ một danh sách không được kiểm tra.
5. Tạo Custom Event `RunBaseline`, kích hoạt bằng một phím chưa bị input khác tiêu thụ sau khi gameplay đã bắt đầu.
6. Chỉ chạy một lần baseline trên một phiên map mới. Nếu gọi lại ở cùng host, RunId không còn là 1; khi ấy phải ghi đó là lượt mới, không ghép log vào oracle ban đầu.

Không dựa vào thứ tự BeginPlay ngẫu nhiên giữa Level Blueprint và ba Actor để bind. Driver chạy theo hành động chủ động sau khi mọi Actor đã BeginPlay. Nếu AttachToHost hoặc IsAvailable chưa đạt, dừng ca setup và tìm nguyên nhân; không dùng delay tùy ý rồi ghi rằng đã bảo đảm mọi lifecycle.

### 9.2. Graph RunBaseline cần làm những gì?

Tạo biến `BaselineRun` kiểu Integer. Graph thực hiện tuần tự và ghi kết quả bool, Error cùng snapshot sau mỗi bước:

1. BoardA.AttachToHost(Host); kiểm tra true.
2. Host.StartPuzzle với Make Array Name: LIGHT, SOUND, PATTERN; kiểm tra true.
3. Đọc Host.GetSnapshot một lần và lưu RunId vào BaselineRun.
4. Host.AcceptObjective(BaselineRun, LIGHT).
5. Gửi lại LIGHT.
6. Gửi DOOR.
7. Gửi SOUND.
8. Gửi PATTERN.
9. Gửi lại PATTERN.
10. BoardB.AttachToHost(Host), rồi đọc BoardB.TryRead.
11. Đọc cả Host.GetSnapshot và BoardA.TryRead để so.

Không lấy RunId mới từ host ngay trước mọi lệnh trong hệ thống sản phẩm rồi giả rằng đã chặn callback cũ. Trong fixture baseline, biến BaselineRun thuộc lượt gửi lệnh; ca restart cố ý giữ mã cũ để kiểm tra từ chối. Nếu tự thay nó bằng mã hiện hành ở thời điểm callback đến, bạn đã gỡ cơ chế phân biệt thế hệ khỏi chính phép thử.

Nếu bool của một bước khác oracle, lưu bước đầu lệch rồi dừng phân loại ca. Không tiếp tục chạy bước cuối và chỉ so ảnh “3/3” để nhận toàn bộ baseline đạt.

### 9.3. Oracle baseline

Mọi hàng dưới thuộc **một** lượt mới. NotificationCount là của BoardA đã bind trước Start; BoardB chưa bind cho đến S9.

| Mốc | Thao tác | Bool / lỗi kỳ vọng | Run / Rev | Phase | Nhận / Bắt buộc | Chuyển Completed | BoardA notifications |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S0 | Attach A, chưa Start | true | 0 / 0 | Dormant | 0 / 0 | 0 | 0 |
| S1 | Start ba ID | true | 1 / 1 | Active | 0 / 3 | 0 | 1 |
| S2 | LIGHT | true | 1 / 2 | Active | 1 / 3 | 0 | 2 |
| S3 | LIGHT lặp | false / ALREADY_ACCEPTED | 1 / 2 | Active | 1 / 3 | 0 | 2 |
| S4 | DOOR | false / UNKNOWN_OBJECTIVE | 1 / 2 | Active | 1 / 3 | 0 | 2 |
| S5 | SOUND | true | 1 / 3 | Active | 2 / 3 | 0 | 3 |
| S6 | PATTERN | true | 1 / 4 | Completed | 3 / 3 | 1 | 4 |
| S7 | PATTERN lặp sau terminal | false / NOT_ACTIVE | 1 / 4 | Completed | 3 / 3 | 1 | 4 |
| S8 | Đọc A nhiều lần | true từ TryRead | 1 / 4 | Completed | 3 / 3 | 1 | 4 |
| S9 | Attach B muộn | true, B đọc Completed | 1 / 4 | Completed | 3 / 3 | 1 | A=4, B=0 |

S9 là điểm rất quan trọng: B không cần nhận lại LIGHT/SOUND/PATTERN. Nếu giải pháp chỉ hoạt động khi mọi bảng có mặt ngay từ Start, nó vẫn đang lệ thuộc lịch trình trình bày.

### 9.4. Các ca độc lập, không cộng dồn

| Ca | Chuẩn bị | Hành động và kết quả cần đối chiếu |
| --- | --- | --- |
| I01 Không observer | Phiên map mới, không Attach A/B và không CreateWidget | Gửi ba ID hợp lệ; host vẫn Run1/Rev4/Completed/3/3/1 |
| I02 Đóng bảng giữa lượt | Phiên mới, A/B cùng bind; Start và nhận LIGHT | Detach A; nhận SOUND/PATTERN; host Completed, B cập nhật, A TryRead false |
| I03 Bind cùng nguồn hai lần | Phiên mới, A Attach host hai lần | Start chỉ tăng notifications của A từ 0 lên 1, không lên 2 |
| I04 Lượt cũ đến muộn | Hoàn thành Run1 rồi Start cùng tập thành Run2 | Accept với RunId1 bị WRONG_RUN; Run2 vẫn Rev1/Active/0/3/0 |
| I05 Abort | Phiên mới, Start và nhận LIGHT | Abort đúng lượt cho Rev3/Aborted/1/3/0; nhận SOUND sau đó bị NOT_ACTIVE |
| I06 Config lỗi sau terminal | Hoàn thành một lượt, chụp snapshot | Start tập rỗng hoặc trùng bị từ chối; snapshot terminal cũ giữ nguyên |
| I07 Nguồn mới không hợp lệ | A đang bind host hợp lệ | Attach nullptr bị từ chối, A vẫn đọc nguồn cũ; không làm mất binding cũ |
| I08 Host kết thúc | A đang bind host | Kết thúc/destroy host theo đường engine; TryRead không dùng dữ liệu cũ; không dereference raw pointer đã hết hiệu lực |
| I09 Ngoài phạm vi mạng | Phiên listen/server/client riêng | Host từ chối do guard; chỉ nhận rằng môi trường không được fixture hỗ trợ, không nhận multiplayer PASS |
| I10 Tái nhập | Harness C++ riêng dùng listener chỉ thử một lệnh lồng trong publish | Lệnh lồng bị PUBLISH_IN_PROGRESS, không tạo revision lồng; ghi rõ harness bổ sung, không giả đã có trong code trên |

I10 là yêu cầu kiểm chứng mở rộng, không nằm trong test native đã cung cấp và không được báo đã chạy vì code có guard. Không sửa observer thành nơi gửi lệnh trong bản baseline chỉ để tạo ca này, rồi quên trả lại hợp đồng đọc của nó.

## 10. Quyết định thiết kế và giới hạn ngoại lệ

**Set thay cho đếm sự kiện.** Count chỉ được suy từ các ID khác nhau đã nhận. Đổi sang bài “ba mảnh cùng loại” cần định danh từng mảnh hoặc luật số lượng khác, không chỉ xóa kiểm tra trùng.

**Snapshot thay cho event log.** Bên gắn muộn đọc kết quả hiện tại; nó không biết số lệnh sai từng gửi. Muốn audit hoặc replay phải có kênh lưu lịch sử riêng, không lấy revision làm số lần bấm.

**Hai tầng validation.** Model kiểm tra luật; host kiểm tra bối cảnh. Start khi đang Active trả RUN_ALREADY_ACTIVE trước khi xét cấu hình. Muốn thử lỗi tập rỗng, dùng model mới hoặc trạng thái terminal.

**Đóng listener khác hủy lượt.** Detach/EndPlay của observer không có đủ ý nghĩa để Abort. Nếu rời màn phải hủy lượt theo đặc tả sản phẩm, caller có thẩm quyền cần một lệnh rõ ràng. Fixture không giữ kết quả qua map.

**Commit có giới hạn.** CandidateRequired giúp nhánh validation Start giữ snapshot cũ. Nó không bảo đảm phục hồi lỗi cấp phát fatal, crash hoặc side effect callback tùy ý. Core không mở cửa, SaveGame, tải map hay chạy animation; Completed đúng không chứng minh những hệ thống đó đã thành công.

BeginPlay của host chỉ mở adapter, không reset model. Các oracle bắt đầu từ instance mới của một phiên map mới. Không suy rằng unload/reload một streaming level luôn tạo Actor mới; nếu muốn tái sử dụng cùng instance sau EndPlay, cần đặc tả reset và ca riêng.

Các UCLASS được đánh dấu C++ final và được đặt trực tiếp vào Level, không cần Blueprint con. Widget Blueprint gọi UFUNCTION đã xuất. Muốn bỏ final để tùy biến phải rà lại giả định callback/lifecycle.

### 10.1. Bàn giao ca đầu-cuối và nhánh dừng

Bộ sản phẩm của ca gồm bảy tệp ở mục 4–8, cấu hình dependency của module, map `L_GalleryPuzzleRules`, graph `RunBaseline` và hồ sơ S0–S9. Đầu vào là tập LIGHT/SOUND/PATTERN cùng chuỗi báo LIGHT, LIGHT, DOOR, SOUND, PATTERN, PATTERN. Đầu ra baseline cần thu là host Run1/Rev4/Completed/Accepted3/Required3/Transitions1, BoardA có 4 notification và BoardB gắn muộn đọc cùng kết quả với 0 notification. Mỗi giá trị là oracle cần đối chiếu, chưa phải log của một phiên Unreal đã chạy.

Năm quyết định ở trên phải được đọc cùng nhau: tập ID ngăn báo trùng thay luật; snapshot cho người đọc muộn; model/host tách luật khỏi World; binding riêng tách việc đóng bảng khỏi hủy lượt; validation trước commit giữ kết quả cũ khi cấu hình mới bị từ chối. Chúng có đánh đổi cụ thể. Bảng chỉ biết count không thể tự vẽ tên từng trạm đã nhận, revision không tái dựng được lệnh sai, và fixture không lưu kết quả qua map. Muốn các khả năng ấy cần mở rộng hợp đồng dữ liệu cùng oracle, không giao cho widget đoán hoặc ghi ngược vào luật.

**Ngoại lệ trước commit:** Sau một lượt Completed, Start với {X,X} phải trả DUPLICATE_REQUIRED_ID và giữ đủ sáu trường snapshot; Start rỗng cũng giữ kết quả cũ. Nhưng Start khi đang Active được kiểm tra trước cấu hình, nên trả RUN_ALREADY_ACTIVE thay vì lỗi ID. Dựng ca đúng trạng thái trước khi đối chiếu mã lỗi. Nếu host chưa sẵn sàng hoặc ngoài Standalone, việc bị adapter từ chối chưa kiểm chứng đường validation của model.

**Ngoại lệ khi gắn và đọc:** Attach nguồn mới không hợp lệ bị chặn trước khi bỏ binding cũ; A vẫn được phép đọc nguồn cũ còn hợp lệ. Ngược lại, khi chính host đang quan sát đã EndPlay, TryRead phải trả false và output mặc định; model có thể vẫn lưu Completed nhưng nó không còn là nguồn gameplay hiện hành để UI tiếp tục dùng. Không gọi lại qua raw pointer cũ để cố xác nhận cache đúng. Nhánh SUBSCRIPTION_REJECTED cũng phải được ghi riêng, không gán cho nó kết quả đã đổi nguồn thành công.

**Giới hạn side effect sau commit:** Notification không phải một bước xin phép hoàn thành. Khi TryAccept cuối đã commit, lỗi ở một lớp trình bày không mang nghĩa model tự rollback thành Active. Fixture chỉ chấp nhận listener đọc/copy trong Broadcast; không cung cấp cơ chế khôi phục từ callback tùy ý hủy host, đổi World hoặc làm tiến trình kết thúc. Dừng nghiệm thu khi hợp đồng listener bị phá và thiết kế lại đường side effect trước khi dùng kết quả để mở cửa hoặc lưu game.

### 10.2. Phân loại chứng cứ trước khi nhận kết quả

Giữ nguyên trạng thái NOT RUN của bảy cổng ở mục 15 cho tới khi có quan sát đúng loại. Một lượt báo cáo cần gắn engine patch/build, target/configuration, NetMode, module/macro thực tế, tên test và identity Host/Board của cùng phiên. Không ghép log model test với ảnh một binary cũ để nhận tích hợp của mã mới.

- UHT/compiler chưa đạt: dừng trước các cổng runtime, giữ lỗi đầu tiên. Không thấy tên test chỉ cho biết cổng đăng ký chưa đạt, chưa chứng minh luật sai hay đúng.
- Model test đạt trong môi trường đã ghi: chỉ nhận các assertion thực sự có trong `RunTest`. I02/I03/I08 về observer và I10 về tái nhập vẫn cần chứng cứ riêng; test model không tạo những đối tượng ấy.
- I01 không có widget đạt: chứng minh host vẫn hoàn thành trong ca map đó. Nó khác với chứng cứ chạy headless, dedicated server hoặc runner CI; EditorContext không tự cấp các kết luận ấy.
- Một hàng baseline lệch: ghi bool/error cùng snapshot tại bước đầu lệch, giữ các bước chưa thực hiện là chưa thử. Không tiếp tục tới ảnh 3/3 rồi đổi expected để che một lần báo trùng đã tăng revision sai.
- Ca teardown hoặc gắn muộn: ghi thời điểm attach/detach và từng NotificationCount theo đúng observer; nhiều lần đọc hoặc refresh không được cộng như notification mới.

Các cổng này phân biệt ý định kiến trúc với bằng chứng thực thi. Rà source có thể xác nhận nơi đặt điều kiện thắng, nhưng không thay cho build, assertion hoặc kết quả tích hợp của đúng phiên engine.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân hoặc hệ quả | Cách sửa có thể đối chiếu |
| --- | --- | --- |
| Không mở widget thì không thắng | Luật nằm trong callback UI hoặc biến đếm widget | Gọi model/host trong I01; chuyển quyết định đủ tập về model |
| Một trạm phát hai lần làm tăng hai | Đếm sự kiện thay vì kiểm tra ID đã nhận | Dùng Accepted set và giữ S3 không đổi revision/count |
| Đổi số ô UI làm thay mục tiêu | Mẫu số được lấy từ container trình bày | Chốt RequiredIds ở Start; UI chỉ đọc RequiredCount |
| Bảng mở muộn luôn 0 | Chỉ chờ notification xảy ra trong quá khứ | Bind rồi lấy snapshot hiện tại, đối chiếu S9 |
| Đóng A khiến B im lặng | Cleanup Clear toàn bộ multicast | Remove đúng handle của A trên đúng source, chạy I02 |
| Attach hai lần nhận hai callback | Mỗi Attach Add thêm một binding | Kiểm tra cùng source/handle, giữ I03 chỉ một notification |
| Completed phát sinh từ callback animation | Hiệu ứng trình bày là điều kiện luật | Phase chuyển ngay ở lần Accept cuối, animation chỉ đọc |
| Run2 nhận đóng góp của Run1 | Callback lấy mã lượt mới thay mã đã chụp | Giữ RunId của request, đối chiếu I04 |
| Hiển thị snapshot cũ khi host đã kết thúc | Caller bỏ qua bool của TryRead | Reset output và hiện no-data khi TryRead false |
| Gửi ID ngoài đặc tả vẫn cộng | Chỉ kiểm tra chưa trùng, không kiểm Required | Từ chối DOOR, giữ S4 giống S3 |
| Cho rằng native test đạt tức widget đạt | Trộn kiểm chứng core với tích hợp reflection/UI | Giữ ba cổng riêng: build, model test, map/observer/UI |
| Bỏ guard để “hỗ trợ mạng” | Không có mô hình authority và snapshot replicate đầy đủ | Thiết kế adapter GameMode/GameState riêng trước khi mở phạm vi |
| Mọi false đều được coi là dữ liệu sai | Có thể bị host chặn vì chưa sẵn sàng hoặc publish | Ghi error tầng chặn, dựng ca đúng điều kiện trước khi nhận lỗi luật |
| Quy tắc phụ thuộc listener nào chạy trước | Callback đang sửa dữ liệu làm đầu vào cho callback khác | Commit model trước, listener chỉ copy/đọc cùng snapshot |

## 12. Bài thực hành độc lập

Không mang dữ liệu giữa các bài.

### Bài 1. UI ít ô hơn đặc tả

Lượt mới Required={LIGHT,SOUND,PATTERN}, đã nhận SOUND và PATTERN. Widget thu gọn chỉ vẽ hai ô và cả hai sáng. Nêu snapshot, điều kiện còn thiếu và cách trình bày. Animation thắng chạy nhầm có thay model không?

### Bài 2. Nhận trùng và ID lạ

Model mới Required={RED,BLUE}. Sau Start gửi BLUE, BLUE, GREEN, RED, RED, cùng đúng RunId. Lập bảng bool/error, revision/count/phase. Observer bind trước Start nhận tổng bao nhiêu notification? Không tính các lần đọc.

### Bài 3. Callback lượt trước

Sau Completed của Run1, Start Run2 với Required={A,B}. Callback cũ mang RunId1 báo B, rồi báo A đúng RunId2 tới. Tính snapshot cuối. Vì sao đọc RunId mới nhất để thay token của callback B là sai?

### Bài 4. Mở muộn và đóng bảng

Host mới hoàn thành baseline khi chưa có observer. A Attach, đọc hai lần, Attach lại cùng nguồn rồi Detach. B Attach sau đó. Nêu snapshot/count notification của mỗi bên; Detach có Abort không? B.TryRead phải làm gì khi host kết thúc?

### Bài 5. Cấu hình sai giữ kết quả cũ

Model hiện Run7/Rev4/Completed/Required3/Accepted3/Transitions1. Thử Start {X,X}, rồi tập rỗng. Tính lỗi/snapshot sau mỗi lệnh; tiếp theo Start {X} hợp lệ và nhận X đúng lượt mới cho kết quả gì?

### Bài 6. Đổi luật thật sự

Yêu cầu mới: ít nhất hai trong ba trạm, không cộng trùng. Phản biện cách chỉ vẽ hai ô nhưng giữ model cũ. Viết hợp đồng mới phân biệt AllowedIds/TargetCount và ít nhất bốn ca kiểm chứng, không cần code.

## 13. Câu hỏi tự kiểm tra

1. Vì sao đếm số callback không tương đương đếm số mục tiêu hoàn tất?
2. RequiredCount được lấy từ đâu và vì sao không lấy từ số TextBlock?
3. Sau Completed, gửi lại trạm cuối có nhất thiết trả ALREADY_ACCEPTED không?
4. RunId và Revision giải quyết hai vấn đề khác nhau nào?
5. Tại sao notification không cần listener trả “đồng ý hoàn thành”?
6. Observer bind muộn cần thao tác nào ngoài việc đăng ký?
7. NotificationCount=0 sau Attach có chứng minh chưa có tiến độ không?
8. TryRead false có cho phép caller giữ nguyên banner của snapshot lần trước không?
9. Native Automation Test trong bài có chứng minh phiên dedicated server đã chạy không?
10. Vì sao bỏ Standalone guard không đủ để biến fixture thành multiplayer?

## 14. Đáp án và gợi ý đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Run1/Rev3/Active/2/3/Transitions0; LIGHT còn thiếu. Vẽ 2/3 hoặc ghi rõ danh sách thu gọn. Animation không ghi model, nên sửa điều kiện banner/nguồn UI, không gửi LIGHT giả.

**Bài 2.** Start: Run1/Rev1/Active/0/2/0. BLUE true→Rev2/Active/1/2/0; BLUE false/ALREADY_ACCEPTED giữ Rev2; GREEN false/UNKNOWN_OBJECTIVE giữ Rev2; RED true→Rev3/Completed/2/2/1; RED cuối false/NOT_ACTIVE giữ Rev3. Ba notification: Start và hai ID được nhận.

**Bài 3.** B mã cũ false/WRONG_RUN; A mã mới true. Cuối Run2/Rev2/Active/1/2/0. Đổi token thành mã hiện hành biến kết quả cũ thành lệnh có vẻ mới; model không biết lịch sử thật của callback.

**Bài 4.** Host Completed/3/3/1 không cần listener. A đọc ngay kết quả khi Attach, notifications=0; đọc/Attach cùng nguồn không tăng. Detach khiến A.TryRead false/output mặc định, không Abort. B Attach thấy Completed, notifications=0. Host kết thúc thì B.TryRead reset output/false, UI no-data thay vì dùng snapshot cũ như nguồn hiện hành.

**Bài 5.** {X,X}: false/DUPLICATE_REQUIRED_ID; rỗng: false/INVALID_REQUIRED_COUNT; cả hai giữ Run7/Rev4/Completed/3/3/1. Start {X}: Run8/Rev1/Active/0/1/0. Nhận X với mã8: Run8/Rev2/Completed/1/1/1.

**Bài 6.** AllowedIds là ba ID khác nhau; TargetCount=2, Accepted là tập con không trùng; đủ ngưỡng thì hoàn thành. Validate 1≤TargetCount≤AllowedIds.Num. Ca cần có: một ID chưa đủ; hai ID khác nhau đủ; lặp một ID không đủ; ID ngoài tập bị từ chối; thêm target vượt miền và báo sau terminal. Luật/ngưỡng và oracle đổi tại model, không tại số ô.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Trong fixture, Start đã phát một notification dù AcceptedCount còn 0; một thay đổi có thể gọi nhiều listener, còn bên gắn muộn không thấy event cũ. Lệnh bị model từ chối không publish. Vì vậy phải đọc tập/count của model, không lấy số callback làm số mục tiêu.
2. Từ Required đã chốt, không từ TextBlock có thể đổi theo layout/ngôn ngữ.
3. Không: Phase được kiểm trước duplicate; terminal trả NOT_ACTIVE và giữ dữ liệu.
4. RunId phân biệt lượt; Revision phân biệt thay đổi trong cùng lượt.
5. Quyền xét luật thuộc model; thiếu listener hoặc khác thứ tự không đổi kết quả.
6. Đọc snapshot hiện tại sau bind, không chờ event quá khứ phát lại.
7. Không: đó là số thông báo từ lúc bind, còn lượt có thể đã Completed trước đó.
8. Không: false/output reset yêu cầu no-data, hoặc một bản lịch sử có nhãn riêng.
9. Không: EditorContext/không UI khác với chứng cứ target/runner dedicated hay headless.
10. Chưa có quyền gửi mạng, snapshot replicate, readiness client hoặc ca kiểm chứng tương ứng.

</details>

## 15. Checklist nghiệm thu và hồ sơ chứng cứ

- [ ] Required/Accepted chỉ thuộc model; UI không ghi kết quả.
- [ ] Đối chiếu S0–S9, kể cả count và revision sau từ chối.
- [ ] Nhận trùng không tăng tiến độ hoặc tạo Completed lần thứ hai.
- [ ] I01 hoàn thành không observer/widget.
- [ ] Observer gắn muộn đọc ngay hiện trạng, không replay mục tiêu.
- [ ] Attach lặp không nhân binding; Detach A không ảnh hưởng B.
- [ ] RunId của callback cũ không bị thay bằng lượt mới.
- [ ] TryRead false làm UI chuyển no-data, không giữ kết quả cũ.
- [ ] Lỗi build/đăng ký test được tách khỏi assertion luật.
- [ ] Không nhận packaged, persistence, multiplayer hoặc headless từ baseline.

Hồ sơ gồm bảy tệp, dependency, map/driver và chứng cứ từng ca. Ghi engine patch/build, target/configuration, NetMode, instance và bước đầu lệch; không lấy ảnh 3/3 thay chuỗi lệnh.

| Cổng | Chứng cứ phải có | Hiện có |
| --- | --- | --- |
| Tích hợp | UHT/compiler nhận module | NOT RUN |
| Model | Test đúng tên và assertions | NOT RUN |
| Không UI | I01 Completed theo oracle | NOT RUN |
| Observer | S9 và I02/I03 | NOT RUN |
| Từ chối/lượt | I04–I07 với snapshot trước/sau | NOT RUN |
| Lifecycle | I08 no-data, không dereference cũ | NOT RUN |
| Widget tùy chọn | Đóng mở không đổi luật | NOT RUN |

Build chưa đạt thì dừng runtime, lưu lỗi đầu tiên. Guard từ chối môi trường không là phép thử gameplay hợp lệ. I10 chưa thực hiện vẫn là ca đề xuất, không thành PASS vì có bPublishing.

Thay UI chỉ đổi cách đọc/vẽ; thay đặc tả mục tiêu mới đổi thuật toán và oracle.

## 16. Tài liệu tham khảo chính thức

Các nguồn dưới được đối chiếu theo nhánh UE 5.6 ghi trong liên kết. Chúng mô tả cơ chế engine, không xác nhận bộ mã nguyên gốc của bài đã được build hoặc chạy.

1. [Game Mode and Game State — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): ranh giới luật authority và dữ liệu chia sẻ khi cần mở rộng ngoài Standalone.
2. [Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?application_version=5.6): khai báo/binding có kiểu cho callback C++.
3. [Multi-cast Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/multicast-delegates-in-unreal-engine?application_version=5.6): Add, Remove, Broadcast và giới hạn thứ tự listener.
4. [Dynamic Delegates — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/dynamic-delegates-in-unreal-engine?application_version=5.6): phân biệt callback native của fixture với cơ chế reflection cho Blueprint.
5. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): đặt cleanup sử dụng ở EndPlay và tách nó khỏi thời điểm thu hồi bộ nhớ.
6. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): macro Simple Automation Test, RunTest và vị trí Private/Tests.
7. [Automation Test Framework — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/automation-test-framework-in-unreal-engine?application_version=5.6): phạm vi hạ tầng kiểm thử và nguyên tắc không dựa trạng thái Editor có sẵn.
