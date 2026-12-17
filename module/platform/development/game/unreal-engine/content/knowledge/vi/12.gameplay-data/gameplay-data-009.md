# Tạo bộ màn giải đố dùng cùng cơ chế nhưng khác thông số và điều kiện

> **Trọng tâm bài học:** Ba căn phòng có thể trông khác nhau nhưng vẫn dùng cùng một bộ luật nhận mục tiêu. **Nguyên tắc cốt lõi:** Hãy để dữ liệu mô tả những điểm được phép khác, còn model giữ nguyên ý nghĩa của hoàn thành, ghi trùng, sai mục tiêu và kết thúc lượt; một kết quả false phải được giải thích theo nhánh xử lý, không mặc định là không có thay đổi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định phần cơ chế phải dùng chung và phần biến thiên được biểu diễn bằng dữ liệu.
2. Thiết kế schema đủ chặt để một bộ thông số không tạo ra luật mâu thuẫn.
3. Dựng ba map sử dụng cùng một lớp điều phối nhưng gán ba Data Asset khác nhau.
4. Phân biệt validation cấu hình với điều kiện thắng hoặc thua trong một lượt hợp lệ.
5. Viết ma trận hồi quy chạy cùng thao tác qua nhiều cấu hình và kiểm tra cả nhánh từ chối.
6. Giữ định nghĩa dùng chung tách khỏi tiến độ riêng, ticket của lượt và dữ liệu trình bày.

Bài thuộc chương **Dữ liệu gameplay**, module Unreal Engine với Blueprint và C++. Ca là bộ phòng giải đố bảo tàng ảo, không có chiến đấu hay phần thưởng thật.

**Mốc thiết kế:** C++ UE 5.6, module `GalleryCatalogLab`, Standalone/game thread. Chưa build hoặc chạy trong Unreal; source/asset/graph cần người học dựng. Mọi oracle là kỳ vọng. API ghim 5.5 phải đối chiếu header engine thực.

## 1. Một cơ chế không có nghĩa mọi màn giống nhau

Chép ba graph đếm mục tiêu dễ tạo ba nghĩa khác nhau cho “đã nhận”. Bộ màn này chỉ dùng một model: nhận ID/ticket, ghi nhận mục tiêu phân biệt, xét ngưỡng và ngân sách. Mỗi map gán một Data Asset; geometry và UI không quyết định kết quả.

| Thành phần | Quyền trong ca |
| --- | --- |
| Spec/Data Asset | Định nghĩa bộ luật, không giữ tiến độ khách |
| Validator | Từ chối cấu hình sai, không xử thua một lượt |
| Model | Giữ tiến độ riêng và quyết định terminal |
| Runner | Kiểm tra World, đọc asset, gọi model |
| Driver/UI | Gửi lệnh hoặc đọc snapshot, không tự cộng count |

Data Asset có thể được tạo từ lớp native kế thừa `UDataAsset`. Ta dùng nó lưu định nghĩa, không dùng làm state chung. [Data Assets — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-assets-in-unreal-engine?application_version=5.6)

### 1.1. Ba cấu hình của catalog

| Màn | StageId / version | ObjectiveIds | Condition | K | Budget |
| --- | --- | --- | --- | ---: | ---: |
| Intro | INTRO / 1 | LIGHT, SOUND, PATTERN | All | 3 | 2 |
| Focus | FOCUS / 1 | LIGHT, SOUND, PATTERN, LABEL | AtLeast | 2 | 0 |
| Archive | ARCHIVE / 2 | TEXTILE, WOOD | All | 2 | 1 |

Budget2 cho phép hai ID lạ; ID lạ thứ ba làm Failed. ID đã nhận lại không là ID lạ. Focus chấp nhận bất kỳ hai ID khác nhau trong tập; nếu muốn hai cặp cố định thì K2 không đủ mô tả yêu cầu. Thêm thứ tự, thời hạn hoặc nhóm lồng là mở rộng cơ chế, không chỉ đổi layout.

## 2. Chốt nghĩa trước khi chốt số

Schema hợp lệ khi StageId khác None, version trong `1..9999`, có `1..8` ID không None/không trùng, budget trong `0..3` và enum được hỗ trợ. All buộc K=N; AtLeast buộc `1 <= K < N`. Cấm AtLeast K=N là quy ước biểu diễn chuẩn của fixture, không là giới hạn Unreal.

FName không phân biệt hoa thường: LIGHT/light trùng nhau. FText phù hợp text địa phương hóa, không dùng text UI làm khóa mục tiêu. [Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

Focus N4/K5 là lỗi cấu hình phải từ chối trước Start, không phạt người xem. Focus hợp lệ nhận UNKNOWN lại là diễn biến của lượt, tăng lỗi và có thể Failed.

Start true nghĩa nhận một lượt mới. Report true gồm ID mới và ID lặp; `Added` mới cho biết có tăng. Report false vì UNKNOWN có thể đã sửa Mistakes/Phase; false vì ticket cũ không sửa tiến độ. Ghi bool, Added, error và snapshot cùng lần gọi, không áp quy tắc “false luôn bất biến”.

## 3. Hợp đồng của bộ màn GalleryCatalogLab

### 3.1. Pha và chuyển trạng thái

| Pha hiện tại | Start hợp lệ | Report đúng ticket | Close |
| --- | --- | --- | --- |
| Idle | Mở Active, RunId mới | Từ chối chưa có lượt | Từ chối không có lượt |
| Active | Từ chối RUN_ACTIVE | Nhận ID hoặc tính sai, có thể Completed/Failed | Chuyển Closed |
| Completed | Mở lượt mới nếu cấu hình hợp lệ | Từ chối RUN_NOT_ACTIVE | Chuyển Closed |
| Failed | Mở lượt mới nếu cấu hình hợp lệ | Từ chối RUN_NOT_ACTIVE | Chuyển Closed |
| Closed | Mở lượt mới nếu cấu hình hợp lệ | Từ chối RUN_NOT_ACTIVE | True, không đổi thêm |

Close giữ các count và định danh gần nhất nhưng thay Phase thành Closed. Muốn lưu kết quả Completed/Failed để thống kê, phải chụp kết quả trước Close hoặc thiết kế trường outcome riêng. Bài không tự suy một count đủ ngưỡng trong Closed thành chứng cứ của một sự kiện đã xảy ra.

### 3.2. Ticket và bất biến

RunId tăng trên một model, không reset khi Close/đổi asset. Run1 ở hai runner/map không là cùng lượt: ticket phải đi với endpoint hiện hành. StageId/version cũng không tự là identity bền hay SaveGame.

Trong Active, Accepted là tập phân biệt, count<K và mistakes<=budget. ID lạ không tăng Accepted; trùng không tăng mistakes. Terminal không nhận tiến độ. Start lỗi không cấp ID/đổi model. Mỗi runner copy spec/giữ state riêng dù cùng asset. Không mang ticket/ref từ World hoặc phiên PIE cũ sang nguồn mới.

### 3.3. Luồng xử lý

```mermaid
flowchart TD
    A["Map gán một định nghĩa"] --> B["Actor xác minh context và asset"]
    B --> C["Validator kiểm tra candidate"]
    C -->|Sai| D["Trả lỗi không mở lượt"]
    C -->|Đúng| E{"Model không còn Active"}
    E -->|Không| D
    E -->|Có| F["Copy spec và cấp RunId"]
    F --> G["Active với tiến độ rỗng"]
    G --> H["Nhận ID và ticket"]
    H --> I{"Ticket hiện hành và Active"}
    I -->|Không| J["Từ chối không tăng tiến độ"]
    I -->|Có| K{"ID thuộc định nghĩa"}
    K -->|Không| L["Tăng Mistakes và xét Failed"]
    K -->|Có| M["Thêm vào tập nếu chưa có"]
    M --> N{"Đủ RequiredCount"}
    N -->|Có| O["Completed"]
    N -->|Không| G
    L -->|Còn ngân sách| G
    L -->|Vượt ngân sách| P["Failed"]
    O --> Q["UI đọc snapshot không ghi luật"]
    P --> Q
    J --> Q
```

Model kiểm tra Active trước validation; Actor đọc asset trước gọi model. Sơ đồ không là bảng ưu tiên lỗi chung cho mọi tầng.

## 4. Chuẩn bị module và danh mục artifact

Project C++ riêng GalleryCatalogLab; đổi export macro nếu module khác, giữ generated include đúng tên. Build.cs cần:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Luật/test không cần UMG. Đặt các tệp:

```text
Source/GalleryCatalogLab/
  Public/GalleryStageTypes.h
  Public/GalleryStageDefinition.h
  Public/GalleryStageModel.h
  Public/GalleryStageRunner.h
  Private/GalleryStageDefinition.cpp
  Private/GalleryStageModel.cpp
  Private/GalleryStageRunner.cpp
  Private/Tests/GalleryStageCatalogTest.cpp
```

Types là hợp đồng, Definition chứa validator/asset, Model giữ luật, Runner nối World, Test dùng đúng model ấy.

## 5. Sản phẩm mẫu: bộ màn GalleryCatalogLab dùng chung cơ chế

**Yêu cầu đầu-cuối:** Người biên soạn tạo ba phòng bảo tàng ảo theo catalog ở mục 1.1; người xem gửi ID hiện vật qua cùng một controller. Intro phải nhận đủ ba ID, Focus nhận bất kỳ hai trong bốn ID, Archive nhận đủ hai ID với ngân sách sai riêng. Thay tên phòng, cách bày hiện vật hoặc số ô UI không được thay ý nghĩa Report, duplicate, ticket hay terminal.

**Đầu ra cần dựng:** Tám tệp C++ ở mục 4 tạo thành hợp đồng, validator, model, runner và test; các mục 5–8 đưa toàn bộ phần native của fixture. Mục 9 bổ sung ba Data Asset đã lưu, ba map gán đúng instance và một recipe controller chung, không tạo ba bản sao của thuật toán. Mục 10 là oracle nhận bàn giao cho những đầu vào cụ thể; mục 11 ghi lý do thiết kế và cổng chứng cứ. Đây là sản phẩm nguồn cùng hướng dẫn dựng asset/graph, không phải một project nhị phân đã build hoặc bộ asset đã được chạy thử.

Trước khi tích hợp, người nhận chốt module/export macro và phiên bản engine thực, rồi dựng đúng tên tệp để UHT/compiler kiểm tra lớp phản chiếu. Chỉ sau cổng native mới dựng và đối chiếu catalog, chạy ba phiên map độc lập, kiểm tra log rồi mới xét output đóng gói. Nếu lỗi ở cổng trước, ghi trạng thái chặn của các cổng sau thay vì xem ảnh phòng hoặc tên asset là bằng chứng cơ chế đúng.

### 5.1. GalleryStageTypes.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryStageTypes.generated.h"

UENUM(BlueprintType)
enum class EGalleryGoalCondition : uint8
{
    All,
    AtLeast
};

UENUM(BlueprintType)
enum class EGalleryStagePhase : uint8
{
    Idle,
    Active,
    Completed,
    Failed,
    Closed
};

USTRUCT(BlueprintType)
struct GALLERYCATALOGLAB_API FGalleryStageSpec
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    FName StageId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    int32 ContentVersion = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    TArray<FName> ObjectiveIds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    EGalleryGoalCondition Condition = EGalleryGoalCondition::All;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    int32 RequiredCount = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    int32 MistakeBudget = 0;
};

USTRUCT(BlueprintType)
struct GALLERYCATALOGLAB_API FGalleryStageSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    FName StageId = NAME_None;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 ContentVersion = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 RunId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    EGalleryStagePhase Phase = EGalleryStagePhase::Idle;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 DefinitionSize = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 RequiredCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 AcceptedCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 Mistakes = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Stage")
    int32 MistakeBudget = 0;
};

namespace GalleryStageRules
{
    GALLERYCATALOGLAB_API bool ValidateSpec(
        const FGalleryStageSpec& Spec,
        FString& OutError);
}
```

Snapshot chỉ chứa giá trị, không tự cập nhật; UI phải đọc lại, còn log giữ được dữ kiện của mốc cũ.

BlueprintReadOnly không là bất biến tuyệt đối trong C++; API và copy spec mới giữ hợp đồng của mẫu.

### 5.2. GalleryStageDefinition.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GalleryStageTypes.h"
#include "GalleryStageDefinition.generated.h"

UCLASS(BlueprintType)
class GALLERYCATALOGLAB_API UGalleryStageDefinition : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Stage")
    FGalleryStageSpec Spec;

    bool TryCopyValidated(
        FGalleryStageSpec& OutSpec,
        FString& OutError) const;
};
```

### 5.3. GalleryStageDefinition.cpp

```cpp
#include "GalleryStageDefinition.h"

bool GalleryStageRules::ValidateSpec(
    const FGalleryStageSpec& Spec,
    FString& OutError)
{
    OutError.Reset();

    if (Spec.StageId.IsNone())
    {
        OutError = TEXT("STAGE_ID_EMPTY");
        return false;
    }

    if (Spec.ContentVersion < 1 || Spec.ContentVersion > 9999)
    {
        OutError = TEXT("CONTENT_VERSION_OUT_OF_RANGE");
        return false;
    }

    const int32 Count = Spec.ObjectiveIds.Num();
    if (Count < 1 || Count > 8)
    {
        OutError = TEXT("OBJECTIVE_COUNT_OUT_OF_RANGE");
        return false;
    }

    TSet<FName> Seen;
    for (const FName Id : Spec.ObjectiveIds)
    {
        if (Id.IsNone())
        {
            OutError = TEXT("OBJECTIVE_ID_EMPTY");
            return false;
        }
        if (Seen.Contains(Id))
        {
            OutError = TEXT("OBJECTIVE_ID_DUPLICATED");
            return false;
        }
        Seen.Add(Id);
    }

    if (Spec.MistakeBudget < 0 || Spec.MistakeBudget > 3)
    {
        OutError = TEXT("MISTAKE_BUDGET_OUT_OF_RANGE");
        return false;
    }

    switch (Spec.Condition)
    {
    case EGalleryGoalCondition::All:
        if (Spec.RequiredCount != Count)
        {
            OutError = TEXT("ALL_REQUIRES_DEFINITION_SIZE");
            return false;
        }
        break;

    case EGalleryGoalCondition::AtLeast:
        if (Spec.RequiredCount < 1 || Spec.RequiredCount >= Count)
        {
            OutError = TEXT("AT_LEAST_REQUIRES_STRICT_SUBSET");
            return false;
        }
        break;

    default:
        OutError = TEXT("CONDITION_UNSUPPORTED");
        return false;
    }

    return true;
}

bool UGalleryStageDefinition::TryCopyValidated(
    FGalleryStageSpec& OutSpec,
    FString& OutError) const
{
    OutSpec = FGalleryStageSpec();
    if (!GalleryStageRules::ValidateSpec(Spec, OutError))
    {
        return false;
    }

    OutSpec = Spec;
    return true;
}
```

Validator không clamp RequiredCount để làm một All thiếu số tự nhiên qua cổng. Nếu Intro ghi RequiredCount=2, tác giả phải sửa định nghĩa hoặc thực sự chọn AtLeast; runtime không được tự đoán ý định.

Hàm `TryCopyValidated` không override `IsDataValid`. Vì thế recipe này chưa tích hợp các quy tắc vào lệnh Validate Assets của Editor. Hệ Data Validation có các điểm mở rộng riêng, gồm override trên UObject hoặc validator chuyên biệt; muốn dùng chúng cần thêm adapter và chứng cứ riêng. [Data Validation — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6)

## 6. Model dùng chung cho mọi cấu hình

### 6.1. GalleryStageModel.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryStageTypes.h"

class GALLERYCATALOGLAB_API FGalleryStageModel
{
public:
    bool Start(
        const FGalleryStageSpec& Candidate,
        int32& OutRunId,
        FString& OutError);

    bool Report(
        FName ObjectiveId,
        int32 ExpectedRunId,
        bool& bOutAdded,
        FString& OutError);

    bool Close(FString& OutError);

    FGalleryStageSnapshot Read() const
    {
        return State;
    }

private:
    FGalleryStageSpec EffectiveSpec;
    TSet<FName> Accepted;
    FGalleryStageSnapshot State;
    int32 LastIssuedRunId = 0;
};
```

Model không cần biết Intro là map hay cửa sổ nào. Nó nhận giá trị Candidate, giữ EffectiveSpec riêng và chỉ dùng các field đã được schema cho phép. Không có nhánh `if StageId == FOCUS` trong thuật toán.

### 6.2. GalleryStageModel.cpp

```cpp
#include "GalleryStageModel.h"

bool FGalleryStageModel::Start(
    const FGalleryStageSpec& Candidate,
    int32& OutRunId,
    FString& OutError)
{
    OutRunId = 0;
    OutError.Reset();

    if (State.Phase == EGalleryStagePhase::Active)
    {
        OutError = TEXT("RUN_ACTIVE");
        return false;
    }

    if (!GalleryStageRules::ValidateSpec(Candidate, OutError))
    {
        return false;
    }

    if (LastIssuedRunId == MAX_int32)
    {
        OutError = TEXT("RUN_ID_EXHAUSTED");
        return false;
    }

    FGalleryStageSnapshot Next;
    Next.StageId = Candidate.StageId;
    Next.ContentVersion = Candidate.ContentVersion;
    Next.RunId = ++LastIssuedRunId;
    Next.Phase = EGalleryStagePhase::Active;
    Next.DefinitionSize = Candidate.ObjectiveIds.Num();
    Next.RequiredCount = Candidate.RequiredCount;
    Next.MistakeBudget = Candidate.MistakeBudget;

    EffectiveSpec = Candidate;
    Accepted.Reset();
    State = Next;
    OutRunId = State.RunId;
    return true;
}

bool FGalleryStageModel::Report(
    FName ObjectiveId,
    int32 ExpectedRunId,
    bool& bOutAdded,
    FString& OutError)
{
    bOutAdded = false;
    OutError.Reset();

    if (State.RunId == 0)
    {
        OutError = TEXT("NO_RUN");
        return false;
    }

    if (ExpectedRunId != State.RunId)
    {
        OutError = TEXT("STALE_RUN");
        return false;
    }

    if (State.Phase != EGalleryStagePhase::Active)
    {
        OutError = TEXT("RUN_NOT_ACTIVE");
        return false;
    }

    if (!EffectiveSpec.ObjectiveIds.Contains(ObjectiveId))
    {
        ++State.Mistakes;
        if (State.Mistakes > State.MistakeBudget)
        {
            State.Phase = EGalleryStagePhase::Failed;
        }
        OutError = TEXT("OBJECTIVE_UNKNOWN");
        return false;
    }

    if (Accepted.Contains(ObjectiveId))
    {
        return true;
    }

    Accepted.Add(ObjectiveId);
    State.AcceptedCount = Accepted.Num();
    bOutAdded = true;

    if (State.AcceptedCount >= State.RequiredCount)
    {
        State.Phase = EGalleryStagePhase::Completed;
    }

    return true;
}

bool FGalleryStageModel::Close(FString& OutError)
{
    OutError.Reset();

    if (State.RunId == 0)
    {
        OutError = TEXT("NO_RUN");
        return false;
    }

    if (State.Phase != EGalleryStagePhase::Closed)
    {
        State.Phase = EGalleryStagePhase::Closed;
        Accepted.Reset();
    }

    return true;
}
```

### 6.3. Ranh giới của thuật toán

Validator chuẩn hóa K, nên Report không cần nhánh riêng theo StageId. Trong Active, ID lặp true/Added=false không tính sai; sau terminal, cùng ID bị RUN_NOT_ACTIVE chặn trước cổng trùng.

UNKNOWN chỉ tăng trong Active với ticket đúng. Giá trị lớn nhất là budget+1, tối đa4; sau Failed không increment tiếp. Close xóa tập Accepted nhưng giữ snapshot/spec gần nhất: count trong Closed là lịch sử, không dùng để nhận lệnh hoặc hứa đã trả mọi allocation về hệ điều hành. Fixture không có transaction phục hồi lỗi fatal.

## 7. Actor runner: cùng một lớp cho cả ba map

### 7.1. GalleryStageRunner.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryStageModel.h"
#include "GalleryStageRunner.generated.h"

class UGalleryStageDefinition;

UCLASS()
class GALLERYCATALOGLAB_API AGalleryStageRunner : public AActor
{
    GENERATED_BODY()

public:
    AGalleryStageRunner();

    UFUNCTION(BlueprintCallable, Category = "Gallery Stage")
    bool StartConfigured(int32& OutRunId, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Stage")
    bool ReportObjective(
        FName ObjectiveId,
        int32 ExpectedRunId,
        bool& bOutAdded,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery Stage")
    bool CloseStage(FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery Stage")
    bool ReadStage(FGalleryStageSnapshot& OutSnapshot) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(EditInstanceOnly, Category = "Gallery Stage")
    TObjectPtr<UGalleryStageDefinition> Definition = nullptr;

    FGalleryStageModel Model;
    bool bAvailable = false;

    bool CheckContext(FString& OutError) const;
};
```

### 7.2. GalleryStageRunner.cpp

```cpp
#include "GalleryStageRunner.h"

#include "Engine/World.h"
#include "GalleryStageDefinition.h"

AGalleryStageRunner::AGalleryStageRunner()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;
}

void AGalleryStageRunner::BeginPlay()
{
    Super::BeginPlay();
    bAvailable = true;
}

bool AGalleryStageRunner::CheckContext(FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    const UWorld* World = GetWorld();
    if (!bAvailable || !World || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone
        || !HasAuthority())
    {
        OutError = TEXT("RUNNER_UNAVAILABLE");
        return false;
    }

    return true;
}

bool AGalleryStageRunner::StartConfigured(
    int32& OutRunId,
    FString& OutError)
{
    OutRunId = 0;
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (!IsValid(Definition.Get()))
    {
        OutError = TEXT("DEFINITION_MISSING");
        return false;
    }

    FGalleryStageSpec Candidate;
    if (!Definition->TryCopyValidated(Candidate, OutError))
    {
        return false;
    }

    return Model.Start(Candidate, OutRunId, OutError);
}

bool AGalleryStageRunner::ReportObjective(
    FName ObjectiveId,
    int32 ExpectedRunId,
    bool& bOutAdded,
    FString& OutError)
{
    bOutAdded = false;
    if (!CheckContext(OutError))
    {
        return false;
    }

    return Model.Report(
        ObjectiveId, ExpectedRunId, bOutAdded, OutError);
}

bool AGalleryStageRunner::CloseStage(FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    return Model.Close(OutError);
}

bool AGalleryStageRunner::ReadStage(
    FGalleryStageSnapshot& OutSnapshot) const
{
    OutSnapshot = FGalleryStageSnapshot();
    FString Error;
    if (!CheckContext(Error))
    {
        return false;
    }

    OutSnapshot = Model.Read();
    return true;
}

void AGalleryStageRunner::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAvailable = false;
    FString IgnoredError;
    Model.Close(IgnoredError);
    Super::EndPlay(EndPlayReason);
}
```

Runner không tự Start ở BeginPlay. Driver chỉ gửi sau ReadStage=true; không dùng Delay ngẫu nhiên làm đảm bảo readiness.

EndPlay thu quyền dùng trước khi đóng model. Chữ ký và mục đích của hook này được Epic công bố cho việc Actor rời level; nó không thay thế cho một API lưu kết quả qua map. [AActor::EndPlay — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5)

### 7.3. Thứ tự từ chối của adapter

Actor đọc asset trước Model.Start, còn model trực tiếp chặn Active trước validation. Vì vậy cần ghi tầng phát lỗi, không bắt hai API có cùng thứ tự lỗi khi input sai nhiều mặt.

OutRunId bị reset0 khi Start thất bại. Driver dùng CandidateRunId cục bộ và chỉ thay ticket đã lưu khi true; không làm mất ticket của lượt vẫn Active. ReadStage=false không cho phép tiêu thụ snapshot mặc định như dữ liệu thật. UI phải có trạng thái nguồn khả dụng và ngừng gọi endpoint hết vòng đời.

## 8. Test cùng cơ chế qua nhiều bộ dữ liệu

Test gọi đúng validator/model, không tạo asset, load map hoặc mô phỏng input thiết bị.

Epic mô tả macro Simple Automation Test/RunTest và vị trí Private/Tests; test không phải UObject reflected. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

### 8.1. GalleryStageCatalogTest.cpp

```cpp
#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"
#include "GalleryStageModel.h"

namespace
{
    FGalleryStageSpec MakeIntro()
    {
        FGalleryStageSpec S;
        S.StageId = FName(TEXT("INTRO"));
        S.ContentVersion = 1;
        S.ObjectiveIds = {
            FName(TEXT("LIGHT")),
            FName(TEXT("SOUND")),
            FName(TEXT("PATTERN"))
        };
        S.Condition = EGalleryGoalCondition::All;
        S.RequiredCount = 3;
        S.MistakeBudget = 2;
        return S;
    }

    FGalleryStageSpec MakeFocus()
    {
        FGalleryStageSpec S = MakeIntro();
        S.StageId = FName(TEXT("FOCUS"));
        S.ObjectiveIds.Add(FName(TEXT("LABEL")));
        S.Condition = EGalleryGoalCondition::AtLeast;
        S.RequiredCount = 2;
        S.MistakeBudget = 0;
        return S;
    }

    FGalleryStageSpec MakeArchive()
    {
        FGalleryStageSpec S;
        S.StageId = FName(TEXT("ARCHIVE"));
        S.ContentVersion = 2;
        S.ObjectiveIds = {
            FName(TEXT("TEXTILE")),
            FName(TEXT("WOOD"))
        };
        S.Condition = EGalleryGoalCondition::All;
        S.RequiredCount = 2;
        S.MistakeBudget = 1;
        return S;
    }

    bool SameSnapshot(
        const FGalleryStageSnapshot& A,
        const FGalleryStageSnapshot& B)
    {
        return A.StageId == B.StageId
            && A.ContentVersion == B.ContentVersion
            && A.RunId == B.RunId
            && A.Phase == B.Phase
            && A.DefinitionSize == B.DefinitionSize
            && A.RequiredCount == B.RequiredCount
            && A.AcceptedCount == B.AcceptedCount
            && A.Mistakes == B.Mistakes
            && A.MistakeBudget == B.MistakeBudget;
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryStageCatalogTest,
    "GalleryCatalog.Rules.SharedMechanism",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryStageCatalogTest::RunTest(const FString& Parameters)
{
    const FName Light(TEXT("LIGHT"));
    const FName Sound(TEXT("SOUND"));
    const FName Pattern(TEXT("PATTERN"));
    const FName Label(TEXT("LABEL"));
    const FName Unknown(TEXT("UNKNOWN"));

    FString Error;
    bool bAdded = false;
    int32 Run = 0;

    FGalleryStageModel Intro;
    if (!TestTrue(TEXT("Intro starts"),
        Intro.Start(MakeIntro(), Run, Error)))
    {
        return false;
    }
    TestEqual(TEXT("First run"), Run, 1);
    TestTrue(TEXT("Intro Light"),
        Intro.Report(Light, Run, bAdded, Error));
    TestTrue(TEXT("Light added"), bAdded);
    TestTrue(TEXT("Intro duplicate"),
        Intro.Report(Light, Run, bAdded, Error));
    TestFalse(TEXT("Duplicate not added"), bAdded);
    TestEqual(TEXT("Duplicate not mistake"), Intro.Read().Mistakes, 0);
    TestTrue(TEXT("Intro Sound"),
        Intro.Report(Sound, Run, bAdded, Error));
    TestTrue(TEXT("Intro still active"),
        Intro.Read().Phase == EGalleryStagePhase::Active);
    TestTrue(TEXT("Intro Pattern"),
        Intro.Report(Pattern, Run, bAdded, Error));
    TestTrue(TEXT("Intro completed"),
        Intro.Read().Phase == EGalleryStagePhase::Completed);

    const FGalleryStageSnapshot IntroDone = Intro.Read();
    TestFalse(TEXT("Terminal report rejected"),
        Intro.Report(Label, Run, bAdded, Error));
    TestEqual(TEXT("Terminal diagnostic"),
        Error, FString(TEXT("RUN_NOT_ACTIVE")));
    TestTrue(TEXT("Terminal unchanged"),
        SameSnapshot(IntroDone, Intro.Read()));

    FGalleryStageModel Focus;
    int32 FocusRun = 0;
    if (!TestTrue(TEXT("Focus starts"),
        Focus.Start(MakeFocus(), FocusRun, Error)))
    {
        return false;
    }
    TestTrue(TEXT("Focus Light"),
        Focus.Report(Light, FocusRun, bAdded, Error));
    TestTrue(TEXT("Focus Label"),
        Focus.Report(Label, FocusRun, bAdded, Error));
    TestTrue(TEXT("Focus completes on subset"),
        Focus.Read().Phase == EGalleryStagePhase::Completed);
    TestEqual(TEXT("Focus accepted two"),
        Focus.Read().AcceptedCount, 2);
    TestEqual(TEXT("Definition still four"),
        Focus.Read().DefinitionSize, 4);

    FGalleryStageModel FocusError;
    int32 ErrorRun = 0;
    if (!TestTrue(TEXT("Focus error fixture starts"),
        FocusError.Start(MakeFocus(), ErrorRun, Error)))
    {
        return false;
    }
    TestFalse(TEXT("Unknown returns false"),
        FocusError.Report(Unknown, ErrorRun, bAdded, Error));
    TestEqual(TEXT("Unknown counted"),
        FocusError.Read().Mistakes, 1);
    TestTrue(TEXT("Zero budget fails on first mistake"),
        FocusError.Read().Phase == EGalleryStagePhase::Failed);
    const FGalleryStageSnapshot Failed = FocusError.Read();
    TestFalse(TEXT("Failed rejects further progress"),
        FocusError.Report(Light, ErrorRun, bAdded, Error));
    TestTrue(TEXT("Failed snapshot unchanged"),
        SameSnapshot(Failed, FocusError.Read()));

    FGalleryStageModel Budget;
    int32 BudgetRun = 0;
    if (!TestTrue(TEXT("Budget starts"),
        Budget.Start(MakeIntro(), BudgetRun, Error)))
    {
        return false;
    }
    for (int32 Index = 1; Index <= 3; ++Index)
    {
        TestFalse(TEXT("Unknown gesture is rejected"),
            Budget.Report(Unknown, BudgetRun, bAdded, Error));
        TestEqual(TEXT("Every active unknown counts"),
            Budget.Read().Mistakes, Index);
        const EGalleryStagePhase Expected = Index <= 2
            ? EGalleryStagePhase::Active
            : EGalleryStagePhase::Failed;
        TestTrue(TEXT("Budget boundary"),
            Budget.Read().Phase == Expected);
    }

    FGalleryStageSpec Bad = MakeIntro();
    Bad.ObjectiveIds.Add(Light);
    int32 CandidateRun = 123;
    TestFalse(TEXT("Invalid start rejected"),
        Intro.Start(Bad, CandidateRun, Error));
    TestEqual(TEXT("Failed start output reset"), CandidateRun, 0);
    TestEqual(TEXT("Duplicate validation"),
        Error, FString(TEXT("OBJECTIVE_ID_DUPLICATED")));
    TestTrue(TEXT("Old result preserved"),
        SameSnapshot(IntroDone, Intro.Read()));

    const int32 OldRun = Run;
    if (!TestTrue(TEXT("Start Archive after terminal"),
        Intro.Start(MakeArchive(), Run, Error)))
    {
        return false;
    }
    TestEqual(TEXT("Same model advances run"), Run, OldRun + 1);
    const FGalleryStageSnapshot BeforeStale = Intro.Read();
    TestFalse(TEXT("Old ticket rejected"),
        Intro.Report(FName(TEXT("TEXTILE")), OldRun, bAdded, Error));
    TestEqual(TEXT("Stale diagnostic"),
        Error, FString(TEXT("STALE_RUN")));
    TestTrue(TEXT("Stale did not charge mistake"),
        SameSnapshot(BeforeStale, Intro.Read()));

    FGalleryStageSpec ActiveBad = MakeArchive();
    ActiveBad.StageId = NAME_None;
    TestFalse(TEXT("Active start rejected first"),
        Intro.Start(ActiveBad, CandidateRun, Error));
    TestEqual(TEXT("Model validation ordering"),
        Error, FString(TEXT("RUN_ACTIVE")));
    TestTrue(TEXT("Active result preserved"),
        SameSnapshot(BeforeStale, Intro.Read()));

    FGalleryStageModel A;
    FGalleryStageModel B;
    FGalleryStageSpec Shared = MakeIntro();
    int32 RunA = 0;
    int32 RunB = 0;
    if (!TestTrue(TEXT("A starts"), A.Start(Shared, RunA, Error))
        || !TestTrue(TEXT("B starts"), B.Start(Shared, RunB, Error)))
    {
        return false;
    }
    Shared.ObjectiveIds.Reset();
    Shared.RequiredCount = 0;
    TestTrue(TEXT("A has copied definition"),
        A.Report(Light, RunA, bAdded, Error));
    TestEqual(TEXT("A progressed"), A.Read().AcceptedCount, 1);
    TestEqual(TEXT("B independent"), B.Read().AcceptedCount, 0);
    TestTrue(TEXT("B also has copied definition"),
        B.Report(Sound, RunB, bAdded, Error));

    TestTrue(TEXT("A closes"), A.Close(Error));
    const FGalleryStageSnapshot Closed = A.Read();
    TestTrue(TEXT("Close repeat succeeds"), A.Close(Error));
    TestTrue(TEXT("Close repeat unchanged"),
        SameSnapshot(Closed, A.Read()));
    TestFalse(TEXT("Closed rejects report"),
        A.Report(Pattern, RunA, bAdded, Error));
    TestEqual(TEXT("B not closed by A"),
        B.Read().AcceptedCount, 1);
    TestTrue(TEXT("B remains active"),
        B.Read().Phase == EGalleryStagePhase::Active);

    FGalleryStageSpec InvalidAll = MakeIntro();
    InvalidAll.RequiredCount = 2;
    TestFalse(TEXT("Noncanonical All rejected"),
        GalleryStageRules::ValidateSpec(InvalidAll, Error));
    TestEqual(TEXT("All diagnostic"),
        Error, FString(TEXT("ALL_REQUIRES_DEFINITION_SIZE")));

    FGalleryStageSpec InvalidSubset = MakeFocus();
    InvalidSubset.RequiredCount = 4;
    TestFalse(TEXT("AtLeast N rejected"),
        GalleryStageRules::ValidateSpec(InvalidSubset, Error));
    TestEqual(TEXT("Subset diagnostic"),
        Error, FString(TEXT("AT_LEAST_REQUIRES_STRICT_SUBSET")));

    return true;
}

#endif
```

### 8.2. Giới hạn của test

EditorContext không đồng nghĩa headless, dedicated hoặc Shipping. Cần log đăng ký và từng assertion; `return true` cuối hàm không xóa lỗi framework đã ghi. Test chưa phủ mọi miền schema/RunId và không tạo asset, map, input hay UI. Guard có trong source không chứng minh nhánh đã chạy. Không tạo UObject/root chỉ để kiểm tra model toàn giá trị.

## 9. Biên soạn ba asset và ba map không nhân bản luật

### 9.1. Asset và manifest

Sau khi build/UHT đạt, tạo ba instance GalleryStageDefinition trong `/Game/GalleryCatalog/Definitions`, điền đúng bảng mục 1.1 và lưu: DA_StageIntro, DA_StageFocus, DA_StageArchive. Mở lại kiểm tra mảng thật, không dùng None làm ô thừa. Không tạo graph cộng tiến độ trong asset.

| Map | Runner class | Definition | Oracle cấu hình |
| --- | --- | --- | --- |
| L_CatalogIntro | GalleryStageRunner | DA_StageIntro | INTRO v1, N3/K3/budget2 |
| L_CatalogFocus | GalleryStageRunner | DA_StageFocus | FOCUS v1, N4/K2/budget0 |
| L_CatalogArchive | GalleryStageRunner | DA_StageArchive | ARCHIVE v2, N2/K2/budget1 |

Mỗi map đặt đúng một native runner và gán Definition trên instance. Dùng cùng BP_GalleryCatalogMode và BP_GalleryCatalogController kế thừa GameModeBase/PlayerController cho cả ba. Cảnh có nền/camera tùy chọn, không tham gia phép xét mục tiêu. Tên map không tự quyết StageId; gán nhầm Intro vào Focus phải bị phát hiện ở manifest, không che bằng nhãn UI.

### 9.2. Recipe controller

Biến SavedRunner kiểu GalleryStageRunner reference mặc định None; SavedRunId integer0. Tạo ResolveOnlyRunner trả Bool/OutRunner: reset output, Get All Actors Of Class trong World hiện tại, chỉ nhận count1/IsValid và ReadStage=true. Sai thì dừng setup, không chọn phần tử đầu. Tìm mỗi lệnh chỉ dành fixture nhỏ, không đề nghị quét World mỗi frame.

Dùng Key Pressed trực tiếp trên controller, không có Widget nhận phím:

| Phím | Lệnh |
| --- | --- |
| R / X / P | Start / Close / chỉ Read |
| 1 / 2 / 3 / 4 | LIGHT / SOUND / PATTERN / LABEL |
| 5 / 6 / 9 | TEXTILE / WOOD / UNKNOWN |

**R:** ResolveOnlyRunner, gọi StartConfigured với CandidateRunId cục bộ. Log rồi chỉ true mới lưu SavedRunner/RunId. False giữ ticket cũ.

**Report(ID):** resolve lại, yêu cầu SavedRunner còn hợp lệ và equality với endpoint hiện hành, SavedRunId>0. Sai ghi DRIVER_NO_CURRENT_TICKET, chưa gọi model. Đúng gọi ReportObjective, ghi bool/Added/error rồi ReadStage. Không cộng count trong controller.

**X:** resolve rồi CloseStage; có thể giữ ticket để thử RUN_NOT_ACTIVE sau đóng. **P:** chỉ ReadStage. EndPlay controller bỏ ref/ticket, không gọi runner cũ. Không thêm tuyến ghi trong Level Blueprint.

### 9.3. Hồ sơ và giới hạn

Sau mỗi lệnh ghi CaseId, Map, RunnerInstance, Call, Bool, Added, Error, ReadBool và toàn snapshot. Added chỉ áp dụng Report; đừng lấy giá trị còn sót vào dòng Start. ReadBool=false thì không tiêu thụ output mặc định.

Ba map được thử ở các phiên riêng. Bài chưa có coordinator tự mở map tiếp, SaveGame hoặc dữ liệu qua travel. RunId của phiên mới không tiếp nối phiên cũ. Trigger hình học sau này gọi cùng API với ID được biên soạn; nó không tự xét điều kiện thắng.

## 10. Ma trận hồi quy: cùng thao tác, khác oracle

### 10.1. Baseline Intro

Mở L_CatalogIntro mới, runner có đúng asset đã lưu. Mỗi hàng dưới nối tiếp hàng trước:

| Mốc | Lệnh | Bool / Added | Pha | Accepted / Mistakes | Ghi chú |
| --- | --- | --- | --- | --- | --- |
| I0 | P | Read=true | Idle | 0 / 0 | Chưa có RunId |
| I1 | R | true / n/a | Active | 0 / 0 | RunId1, K3 |
| I2 | 1 LIGHT | true / true | Active | 1 / 0 | Mục tiêu mới |
| I3 | 1 LIGHT | true / false | Active | 1 / 0 | Không tiêu ngân sách |
| I4 | 9 UNKNOWN | false / false | Active | 1 / 1 | Lỗi nhưng state đã đổi |
| I5 | 2 SOUND | true / true | Active | 2 / 1 | Chưa đủ tất cả |
| I6 | 3 PATTERN | true / true | Completed | 3 / 1 | Kết thúc đúng ngưỡng |
| I7 | 9 UNKNOWN | false / false | Completed | 3 / 1 | Không tính thêm sai sau terminal |
| I8 | X | true / n/a | Closed | 3 / 1 | Snapshot count lịch sử |
| I9 | X | true / n/a | Closed | 3 / 1 | Gọi lặp không mở lượt |
| I10 | R | true / n/a | Active | 0 / 0 | RunId2, không phải reset ID |

Ca ba UNKNOWN dùng lượt riêng; đóng UI không làm Completed thành Active.

### 10.2. Baseline Focus và Archive

Focus dùng phiên map mới, không dùng RunId của Intro:

| Mốc | Lệnh | Bool / Added | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| F0 | R | true / n/a | FOCUS v1, Run1, N4/K2/budget0 |
| F1 | 1 LIGHT | true / true | Active, accepted1 |
| F2 | 1 LIGHT | true / false | Vẫn Active, accepted1 |
| F3 | 4 LABEL | true / true | Completed, accepted2, không cần SOUND/PATTERN |
| F4 | 2 SOUND | false / false | RUN_NOT_ACTIVE, accepted2 |
| F5 | R | true / n/a | Run2, Active, accepted0 |
| F6 | 9 UNKNOWN | false / false | Failed, mistakes1, accepted0 |

Archive cũng là phiên độc lập:

| Mốc | Lệnh | Kết quả kỳ vọng |
| --- | --- | --- |
| A0 | R | ARCHIVE v2, Run1, N2/K2/budget1 |
| A1 | 5 TEXTILE | true/Added=true, Active, accepted1 |
| A2 | 9 UNKNOWN | false, Active, mistakes1 |
| A3 | 6 WOOD | true/Added=true, Completed, accepted2/mistakes1 |
| A4 | 1 LIGHT | false RUN_NOT_ACTIVE, không cộng mistakes |
| A5 | R | Run2 Active, count/error budget mới |
| A6 | 9 UNKNOWN hai lần | Lần đầu Active/mistakes1, lần hai Failed/mistakes2 |

A4 bị terminal chặn; thử LIGHT khi Archive còn Active mới kiểm tra OBJECTIVE_UNKNOWN.

### 10.3. Các ca độc lập bắt buộc

| Ca | Setup / thao tác | Oracle và điều không được suy rộng |
| --- | --- | --- |
| R01 | Intro mới, UNKNOWN ba lần | Active1, Active2, Failed3; lần thứ tư không tăng |
| R02 | Active, bấm R lại | RUN_ACTIVE ở model nếu asset hợp lệ; ticket đã lưu không bị ghi 0 |
| R03 | All N3 nhưng K2 | Validator từ chối; không mở lượt impossible/canonical sai |
| R04 | Focus K4 | Từ chối dạng AtLeast không chuẩn; dùng All nếu thực sự cần cả bốn |
| R05 | Mảng chứa LIGHT/light | Từ chối ID trùng theo FName |
| R06 | Definition=None trên runner riêng | DEFINITION_MISSING; không tự tạo asset tạm để vượt setup |
| R07 | Intro terminal, thử cấu hình sai | Start false giữ snapshot kết quả cũ; OutRunId0 |
| R08 | Start mới trên cùng model rồi gửi ticket trước | STALE_RUN trước xét ID, không tiêu budget |
| R09 | Hai model hoặc runner dùng Intro | A nhận LIGHT không làm B tăng; đóng A không đóng B |
| R10 | Sửa Candidate gốc sau model.Start trong native test | Lượt hiện hành vẫn dùng copy; không là bằng chứng Editor reimport đã thử |
| R11 | Map Focus gán nhầm Intro | Phát hiện mismatch manifest trước thử oracle F; không sửa K trong UI |
| R12 | Lệnh tới runner ngoài Standalone | Adapter từ chối; chưa kiểm chứng replication/multiplayer |
| R13 | ReadStage sau nguồn không dùng được | false và output mặc định; không dereference Actor đã hủy để tạo ca |
| R14 | Read nhiều lần không có lệnh | Snapshot không đổi; refresh UI không thêm Accepted |
| R15 | Đổi geometry/Widget nhưng giữ cùng definition | Luật có thể giữ oracle; vẫn cần kiểm tra tuyến trigger gửi đúng ID |
| R16 | Binary packaged mới mở từng map | Phải xác nhận map/asset thực trong output; PIE không chứng minh cổng này |

R07/R10 native không chứng minh asset/editor. Ghi rõ harness và chỉ nhận ca đã dựng được.

### 10.4. Hồi quy theo catalog

Cùng cơ chế là cùng quan hệ: mục tiêu mới làm tăng count, terminal ở K, lỗi vượt budget và ticket cũ không có quyền. Oracle cụ thể lấy từ definition. Stage mới cần manifest/ca riêng, không subclass chỉ vì tên khác; nếu phải nhánh theo StageId để test qua, xem lại schema.

## 11. Lựa chọn thiết kế và giới hạn cần bàn giao

1. **Một model:** các màn cùng nghĩa duplicate/terminal; chưa có sequence hoặc nhóm lồng. Điều này ngăn một phòng âm thầm nhận ID lặp hai lần chỉ vì graph được chép rồi sửa riêng. Đổi từ “bất kỳ K ID” sang “đúng một cặp đã định trước” phải mở rộng biểu diễn và oracle, không thêm nhánh đặc biệt theo StageId.
2. **Copy spec:** lượt ổn định; live tuning cần policy/version mới. Nếu sửa asset gốc khi đang Active có thể đổi ngay K hoặc tập ID, cùng lịch sử lệnh sẽ cho kết quả khác mà không có một Start được nhận. Chi phí của bản copy là luật mới chỉ có hiệu lực ở một lượt mới hợp lệ; ContentVersion không tự di chuyển tiến độ cũ.
3. **ID khác text UI:** đổi ngôn ngữ không đổi luật; persistence tương lai cần migration tên. FName LIGHT và light là cùng khóa, nên không dùng khác biệt hoa thường để tạo hai hiện vật. Nhãn hiển thị có thể thay đổi độc lập, còn đổi khóa đã phát hành phải được xem là thay hợp đồng dữ liệu.
4. **Validation trước nhận:** không phạt người xem vì asset sai; caller phải phân biệt setup với Failed. All/K thiếu hoặc AtLeast/K=N bị từ chối theo schema hiện tại, không tự clamp hay chuyển thành một điều kiện khác. Khi nhiều điều kiện cùng sai, ghi API được gọi vì thứ tự kiểm tra của adapter và model không hoàn toàn giống nhau.
5. **Snapshot giá trị:** dễ log/thay Widget; không tự có event history hay refresh lifecycle. Một lần ReadStage thành công cho biết trạng thái tại mốc đọc, không giải thích đầy đủ các lệnh đã tạo ra nó; vì vậy log cần đi cùng kết quả lệnh. Khi ReadStage=false, không dùng struct đầu ra mặc định làm bằng chứng lượt đang Idle.
6. **Standalone:** giới hạn nguồn tranh quyền; không chứng nhận protocol mạng. Quyền gọi, ticket và identity qua mạng hoặc qua process chưa được thiết kế trong fixture này. Mở thêm môi trường chạy cần một hợp đồng mới và ca kiểm chứng riêng, không chỉ bỏ nhánh từ chối trong CheckContext.

### 11.1. Điều kiện nhận bàn giao và nhánh ngoại lệ

Người nhận ghép chứng cứ theo đúng một bộ source/binary, catalog và môi trường chạy. Với mỗi phiên map, log phải nối được asset được gán với StageId/version/N/K/budget đọc từ snapshot của đúng runner, rồi nối runner đó với ticket do Start thành công cấp. Ba map có thể đều bắt đầu bằng RunId1; không vì cùng số mà gộp lịch sử hoặc đem SavedRunner của map trước sang map sau.

| Mốc nhận bàn giao | Điều kiện cần quan sát khi thực hiện | Ngoại lệ phải giữ nguyên nghĩa |
| --- | --- | --- |
| Nhận định nghĩa | Manifest đã lưu khớp runtime INTRO/1, FOCUS/1 hoặc ARCHIVE/2 và toàn bộ tham số của hàng tương ứng | Asset tồn tại nhưng gán nhầm vẫn là lỗi catalog, không đổi tên cửa sổ để hợp thức hóa |
| Nhận lệnh Start | Chỉ khi true mới chép CandidateRunId cùng endpoint vào ticket của driver | False/OutRunId0 không có nghĩa model mất lượt cũ; giữ SavedRunId hiện hành và đối chiếu error/state |
| Nhận tiến độ | ID mới trong Active làm Added=true; duplicate hợp lệ trả true nhưng Added=false | UNKNOWN trong Active trả false nhưng tăng Mistakes; nếu vượt budget thì Phase=Failed, không hoàn tác vì bool=false |
| Nhận kết thúc | Intro/Archive đạt All tại K=N; Focus đạt AtLeast ở K=2<N=4 và chặn Report về sau | Ticket cũ hoặc Report sau terminal bị từ chối trước khi tính sai; Close giữ số liệu snapshot lịch sử theo hợp đồng |
| Nhận bản phân phối | Output mới của đúng revision chứa catalog/map cần dùng và có log các phiên độc lập tương ứng | Test model không tạo asset, map hoặc Widget; không dùng một cổng đã qua để điền PASS cho cổng khác |

Nếu một ca lệch, giữ đầu vào, endpoint/ticket, snapshot trước và sau, bool/Added/error và cổng đầu tiên không khớp. Riêng UNKNOWN, snapshot sau lệnh là chứng cứ quyết định đã chạm nhánh tính sai hay bị cổng sớm chặn: cùng false không cho phép suy ra cùng side effect. Không cộng dồn các baseline I/F/A hoặc các ca R độc lập để “đủ số”; mỗi ca phải xuất phát đúng setup được chỉ định ở mục 10.

### 11.2. Cổng chứng cứ và trạng thái chưa thực thi

Giữ engine patch/build, target, source revision, asset paths/nội dung, map/runner identity và kết quả từng ca. Các cổng hiện đều chưa chạy:

| Cổng | Bằng chứng cần có | Hiện có |
| --- | --- | --- |
| Native | UHT/compiler đúng tám file và binary tương ứng | NOT RUN |
| Model | Assertion của GalleryCatalog.Rules.SharedMechanism | NOT RUN |
| Catalog | Ba asset/map đúng manifest, đã lưu/đọc lại | NOT RUN |
| Gameplay | I/F/A và ca biên đúng setup, bool/error/state cùng mốc | NOT RUN |
| UI | Đọc đúng nguồn, không tự ghi luật | NOT RUN |
| Distribution | Output mới có map/asset và chạy đúng cấu hình | NOT RUN |

Build chưa đạt thì dừng runtime, giữ lỗi đầu tiên. Không đóng/mở lại để chụp ảnh Completed thay ca đã lệch. Epic phân biệt build, cook, stage và package; asset có trong editor chưa chứng minh output đã đủ. [Packaging — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6)

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Focus cứ đợi đủ bốn | Gán nhầm asset hoặc UI xét số ô, không đọc Phase/K | So manifest/runtime StageId/version/N/K, để model quyết định |
| Intro nhận LIGHT hai lần là tăng hai | Dùng biến count ở trigger hoặc Widget thay tập Accepted | Gọi Report một tuyến, dùng Added để phân biệt trùng |
| UNKNOWN trả false nên controller trừ Mistakes lại | Hiểu bool là không có side effect | Giữ snapshot model, log error cùng pha sau lệnh |
| Bấm R lỗi xong mọi report thành STALE_RUN | Driver chép OutRunId0 vào ticket đang giữ | Chỉ cập nhật SavedRunId khi Start true |
| Archive đổi tên cửa sổ nhưng chạy luật Intro | Dùng nhãn cảnh thay kiểm tra asset thực | Đọc runtime StageId/version và gán lại Definition đúng instance |
| Một map có hai runner nhưng chọn phần tử đầu | Count setup sai bị che bằng cách chọn tùy tiện | Dừng ở count khác một, sửa composition |
| Active đổi K khi sửa asset | Thuật toán đọc source trực tiếp mỗi Report | Dùng EffectiveSpec copy, chỉ nhận spec mới qua Start hợp lệ |
| Đóng A làm B mất tiến độ | Model/state static hoặc đặt state trong Data Asset | Mỗi runner giữ model riêng, asset chỉ là định nghĩa |
| K=0 làm màn hoàn thành ngay | Không validation hoặc tự “sửa” cấu hình thiếu | Chặn trước Start, không clamp thành một giá trị đoán |
| Close được hiểu là xóa toàn bộ dữ liệu | Nhầm đóng nghiệp vụ với dọn mọi allocation/kết quả | Ghi phạm vi giữ snapshot/spec; thiết kế API reset khác nếu cần |
| RunId1 ở map mới được coi là lượt cũ | Dùng ticket không kèm endpoint | Vô hiệu ref/ticket khi rời World, thêm identity bền nếu có persistence |
| Test model qua nên nhận packaged qua | Nhầm tầng chứng cứ | Giữ cổng asset/map/cook/output riêng và NOT RUN khi chưa thử |
| Thêm deadline nhưng chỉ thêm field TimeLimit | Schema đổi mà thuật toán chưa có clock/lifecycle | Thiết kế cơ chế mới, version và ca biên trước khi công bố hỗ trợ |

## 13. Bài thực hành độc lập

Không dùng nguyên số của baseline để trả lời. Giữ đề riêng với phần tự đối chiếu; mỗi bài bắt đầu bằng fixture được mô tả, không nối state giữa các bài.

### Bài 1. Bốn nhãn nhưng không phải bốn điều kiện

Stage RIVER v3 có IDs {A,B,C,D,E}, AtLeast K3, budget1. Trên lượt mới, gửi A, A, UNKNOWN, C, E, UNKNOWN. Tính sau mỗi lệnh: Bool, Added, AcceptedCount, Mistakes và Phase. Lần UNKNOWN cuối có làm lượt Failed không? Giải thích bằng thứ tự cổng.

### Bài 2. Tác giả chọn hai cách viết cùng nghĩa

Một đề xuất tạo All với N4/K4 và AtLeast với N4/K4 để người thiết kế “chọn tùy thích”. Theo schema của bài, cấu hình nào hợp lệ? Cần sửa gì nếu nhóm quyết định hỗ trợ cả hai biểu diễn? Nêu ít nhất một chi phí kiểm thử, không chỉ sửa điều kiện so sánh.

### Bài 3. Một output lỗi làm mất ticket

Runner đang Active Run7. Driver gọi StartConfigured trên cùng asset hợp lệ, false trả CandidateRunId0. Driver gán SavedRunId=0 rồi gửi một ID hợp lệ. Xác định lỗi ở model hay driver; đề xuất graph đúng và nêu snapshot phải giữ sau Start thất bại.

### Bài 4. Hai map dùng chung định nghĩa

Hai model A/B nhận cùng spec {SUN,MOON,STAR}, All K3, budget0. A nhận SUN; B nhận MOON rồi UNKNOWN. Sau đó caller sửa spec gốc thành {SUN} K1. Tính pha/count của A/B, rồi cho biết Report STAR vào A dùng định nghĩa nào. Việc sửa spec gốc có tự tạo thêm lượt không?

### Bài 5. Thêm điều kiện không có trong schema

Màn ORBIT muốn “nhận SUN rồi mới MOON; hai lần nhầm liên tiếp thì thua, nhận đúng sẽ xóa chuỗi nhầm”. Có thể chỉ điền All/K/budget của bài không? Chỉ ra hai khái niệm còn thiếu và cách phân loại thay đổi: nội dung mới hay cơ chế mới.

### Bài 6. Chọn chứng cứ khi một màn hiển thị sai

Một báo cáo ghi: “Native test qua, map Focus hiện 2/4, nhưng chưa thấy màn hoàn thành nên sửa Widget để nếu Accepted>=2 thì mở cửa.” Hãy nêu ít nhất bốn điều cần kiểm tra trước khi sửa và một nguyên tắc về quyền quyết định mở cửa.

## 14. Câu hỏi tự kiểm tra

1. Cùng cơ chế có buộc ba màn cùng số mục tiêu và cùng điều kiện thắng không?
2. Vì sao validation lỗi không nên chuyển một lượt mới thành Failed?
3. Report true có luôn tăng AcceptedCount không?
4. Report false có luôn giữ nguyên Mistakes không?
5. Vì sao All trong schema vẫn có ích dù Report chỉ so count với K?
6. ContentVersion có tự triển khai migration hoặc SaveGame không?
7. Một RunId có đủ nhận diện lượt qua map hoặc qua process không?
8. ReadStage=false nên được UI thể hiện thế nào?
9. Thêm Widget mới có cần thay Model.Report không?
10. Một native test không tạo widget có chứng minh game đã chạy headless hoặc packaged không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.**

| Lệnh | Bool / Added | Accepted / Mistakes | Phase |
| --- | --- | --- | --- |
| A | true / true | 1 / 0 | Active |
| A | true / false | 1 / 0 | Active |
| UNKNOWN | false / false | 1 / 1 | Active |
| C | true / true | 2 / 1 | Active |
| E | true / true | 3 / 1 | Completed |
| UNKNOWN | false / false | 3 / 1 | Completed |

Lệnh cuối bị cổng RUN_NOT_ACTIVE chặn, không tăng sai lần hai. Không suy từ budget1 rằng mọi UNKNOWN kể cả terminal đều bị tính.

**Bài 2.** All N4/K4 hợp lệ; AtLeast N4/K4 bị AT_LEAST_REQUIRES_STRICT_SUBSET. Nếu hỗ trợ cả hai, cần sửa hợp đồng/validator, ca tương đương, editor hướng dẫn, serial/version hoặc migration nếu dữ liệu cũ được lưu. Thuật toán count có thể vẫn chung nhưng catalog giờ có hai biểu diễn cần kiểm tra nhất quán; không chỉ nới một phép so rồi bỏ oracle.

**Bài 3.** Model giữ Active Run7 và mọi tiến độ; false/0 là output của yêu cầu mới không được nhận. Driver làm mất ticket của caller bằng một Set vô điều kiện. Dùng CandidateRunId cục bộ, chỉ chép vào SavedRunId và SavedRunner khi true; log snapshot trước/sau để nhận RUN_ACTIVE không đổi lượt.

**Bài 4.** A Active accepted1/mistakes0; B Failed accepted1/mistakes1. Cả hai đã copy danh sách ba ID. A nhận STAR được thêm thành accepted2, vẫn Active vì K3; còn cần MOON. Sửa giá trị spec gốc không gọi Start, không đổi lượt, không hồi sinh B. Muốn thay luật phải có một yêu cầu mới được model chấp nhận sau ranh giới phù hợp.

**Bài 5.** Không. Tập không ghi thứ tự nên SUN/MOON hoán đổi vẫn cùng kết quả; Mistakes đang là tổng lũy kế, không là chuỗi liên tiếp có reset. Cần ordered progression và consecutive-mistake policy/state riêng. Đó là mở rộng cơ chế/schema có version và regression, không là một hàng data tương đương của model hiện tại.

**Bài 6.** Kiểm tra binary/map, runtime StageId/version/N/K/Phase, asset đã lưu/manifest, Report/Added và endpoint/Read của UI. Model test không tạo asset nên chưa chứng minh map dùng K2. Mở cửa theo kết quả luật, không thêm điều kiện thắng trong Widget. Phase Completed thì sửa đọc/lifecycle; K sai thì sửa định nghĩa.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Dữ liệu thay tập ID, ngưỡng và budget trong miền được hỗ trợ; nghĩa thao tác/terminal vẫn chung.
2. Chưa có lượt hợp lệ; người xem không nên bị xử thua do tác giả tạo cấu hình không thể dùng. Start phải từ chối trước commit.
3. Không. ID lặp trong Active trả true/Added=false; chỉ ID mới tăng.
4. Không. UNKNOWN trong Active tăng Mistakes rồi trả false. Ticket cũ hoặc terminal lại bị chặn trước increment.
5. Nó biểu đạt ý định và giúp validator buộc K=N; schema tránh cấu hình All nhưng ngưỡng thiếu.
6. Không. Đây chỉ là số nhận diện nội dung trong fixture; không có đọc/ghi bền hay chuyển đổi bản lưu.
7. Không. RunId chỉ đơn điệu trên một model instance. Cần endpoint/identity và chính sách qua ranh giới mới.
8. Hiện nguồn chưa khả dụng hoặc đóng phần hiển thị; không coi snapshot mặc định là tiến độ thật đã xác nhận.
9. Không nếu Widget chỉ đọc cùng hợp đồng. Đổi yêu cầu luật mới là lý do thay model và kiểm chứng lại.
10. Không. Nó chỉ cung cấp chứng cứ các assertion model trong cấu hình runner đã ghi; output, map, asset và môi trường thực thi khác cần cổng riêng.

</details>

## 16. Checklist nghiệm thu và bàn giao

- [ ] Chỉ ra code nào dùng chung và field nào được phép biến thiên giữa ba màn.
- [ ] Lưu ba asset với đúng StageId, version, tập ID, K và ngân sách.
- [ ] Kiểm tra All/K và AtLeast/K theo schema, không tự clamp dữ liệu sai.
- [ ] Xác nhận mỗi map chỉ có một runner và dùng cùng lớp Controller/Model.
- [ ] Ghi ticket vào driver chỉ khi Start thành công; không mất ticket cũ vì output0.
- [ ] Đối chiếu ID lặp, ID lạ, ticket cũ và terminal như bốn tình huống riêng.
- [ ] Kiểm tra UNKNOWN trả false nhưng có thể tăng Mistakes.
- [ ] Chứng minh hai model dùng chung định nghĩa vẫn độc lập bằng ca có tên.
- [ ] Giữ UI/trigger ngoài quyền sửa count hoặc tự quyết điều kiện hoàn thành.
- [ ] Vô hiệu endpoint/ticket khi rời World, không dùng RunId làm định danh bền.
- [ ] Phân loại native test, asset/map, gameplay và packaged bằng chứng riêng.
- [ ] Ghi NOT RUN cho mọi cổng chưa có quan sát thật, giữ lỗi đầu tiên khi ca lệch.

## 17. Tài liệu tham khảo chính thức

Nguồn giải thích engine; GalleryCatalogLab, dữ kiện và oracle là thiết kế riêng, chưa được chứng nhận chạy.

1. [Data Assets — Unreal Engine 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-assets-in-unreal-engine?application_version=5.6): lưu định nghĩa thành asset instance và tạo từ lớp native.
2. [Properties — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): khai báo field phản chiếu, quyền editor/Blueprint và các kiểu tên/text.
3. [Data Validation — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6): điểm mở rộng validator của Editor; fixture chưa nối TryCopyValidated vào hook đó.
4. [Write C++ Tests — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): Simple Automation Test, macro, RunTest và vị trí Private/Tests.
5. [AActor::EndPlay — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5): hook Actor rời level; đối chiếu chữ ký engine thực khi tích hợp 5.6.
6. [Packaging Unreal Engine Projects — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): tách build, cook, stage và package để không nhận PIE thay cho output.
7. [UDataAsset — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UDataAsset?application_version=5.5): lớp cơ sở, module và include Engine/DataAsset.h; không là chứng cứ bộ mã riêng đã compile.
