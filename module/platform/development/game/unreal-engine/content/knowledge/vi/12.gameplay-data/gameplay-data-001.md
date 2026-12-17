# Tách thông số thiết kế khỏi logic bằng cấu trúc dữ liệu và Data Asset

> **Trọng tâm bài học:** Hai quầy trong một triển lãm ảo có thể dùng cùng bộ thông số nhưng không được dùng chung tiến độ của khách. **Nguyên tắc cốt lõi:** Tách dữ liệu định nghĩa khỏi trạng thái của từng lượt: Data Asset mô tả luật đã được biên soạn, một cấu trúc giá trị chụp lại luật được chấp nhận, còn mỗi instance tự giữ tiến độ của mình.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân loại một trường thành thông số thiết kế, trạng thái runtime hoặc dữ liệu chỉ phục vụ trình bày.
2. Dùng `USTRUCT` mô tả một bộ thông số có kiểu và dùng `UDataAsset` lưu bộ thông số thành asset có thể chọn trong Editor.
3. Đọc cấu hình qua một cổng validation, không coi metadata của Details panel là hàng rào runtime.
4. Cho hai Actor tham chiếu cùng một định nghĩa nhưng giữ hai bản tiến độ độc lập.
5. Chỉ công bố cấu hình mới sau khi hợp đồng dữ liệu và điều kiện bắt đầu lượt đều đạt.
6. Phân biệt kiểm tra model, tích hợp asset và bằng chứng chạy trong engine; không suy từ mã nguồn thành kết quả thực thi.

## 1. Thông số dùng chung không phải tiến độ dùng chung

A và B là hai quầy của triển lãm ảo. Cùng một bộ luật yêu cầu GLASS/TEXTILE/CERAMIC, cho hai gợi ý và 100 điểm minh họa, mỗi gợi ý trừ 10. Điểm không đổi ra tiền hay phần thưởng ngoài đời.

Đặt số trực tiếp vào hàm nhận panel khiến tour khác phải sửa logic. Nhưng đưa cả HintsUsed và AcceptedPanelIds vào asset dùng chung lại làm A thay đổi tiến độ của B.

| Dữ liệu | Chủ thể |
| --- | --- |
| ID/revision, panel bắt buộc, budget, giá trị và mức trừ | Định nghĩa trong Data Asset |
| Bản luật đã được chấp nhận | Spec giá trị của từng lượt |
| RunId, pha, panel đã nhận, hints, điểm | Model riêng của mỗi quầy |
| Asset path, nhãn quầy, diagnostic | Actor/view để truy vết |

Không cần tạo nhiều lớp chỉ vì mẫu có nhiều lớp; điều phải giữ là quyền sửa và lifecycle. Hai biến trỏ cùng một Actor vẫn chỉ có một tiến độ, còn hai model riêng có thể cùng nhận một giá trị luật.

## 2. Hai công cụ cho hai nhu cầu

### 2.1. Struct mô tả giá trị

USTRUCT cùng GENERATED_BODY và property cho reflection biết kiểu để Blueprint đọc được. Nó không tự là asset Content Browser hoặc một UObject có danh tính riêng. [Structs — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6)

Spec của bài chỉ chứa FName, số nguyên và mảng FName. Copy tạo bộ giá trị thích hợp để chụp luật. Nếu thêm UObject pointer, copy không tự clone mục tiêu; phải phân tích từng thành viên.

### 2.2. Data Asset lưu định nghĩa có danh tính

UGallerySessionDefinition là lớp native; DA_Tour_Intro là asset instance; A/B là hai Actor instance tham chiếu asset. Không dùng Class Default Object để chứa tiến độ. API UDataAsset công bố header Engine/DataAsset.h và hỗ trợ tạo asset từ lớp con native. [UDataAsset — Epic API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UDataAsset?application_version=5.5)

UPrimaryDataAsset bổ sung Primary Asset Id và asset bundle cho Asset Manager. Ca nhỏ này dùng tham chiếu trực tiếp, không triển khai tải theo nhu cầu. Đổi lớp cha không tự tạo validation, SaveGame hay state riêng. Khi cần kế thừa dữ liệu phức tạp, đánh giá Data Only Blueprint riêng thay vì xem duplicate asset là kế thừa. [Data Assets — Epic hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-assets-in-unreal-engine)

## 3. Hợp đồng của sản phẩm GalleryDataLab

### 3.1. Hai bộ định nghĩa

| Trường | DA_Tour_Intro | DA_Tour_Compact |
| --- | --- | --- |
| ProfileId | INTRO | COMPACT |
| Revision | 1 | 2 |
| RequiredPanelIds | GLASS, TEXTILE, CERAMIC | WOOD, PAPER |
| HintBudget | 2 | 1 |
| CompletionValue | 100 | 60 |
| HintPenalty | 10 | 15 |

`Revision` là số do nhóm nội dung quản lý. Nó không tự tăng khi nhấn Save, không phải hash của asset và không chứng minh nội dung của hai asset có cùng ID thực sự giống nhau.

### 3.2. Miền dữ liệu và validation

Một bộ luật được nhận khi:

- ProfileId khác None.
- Revision nằm trong 1..1.000.000.
- Có 1..8 ID panel, không None và không trùng theo phép so sánh FName.
- HintBudget trong 0..5, CompletionValue trong 0..1.000, HintPenalty trong 0..200.
- `HintBudget * HintPenalty <= CompletionValue`.

Thứ tự kiểm tra số nguyên có chủ đích: chỉ tính tích sau khi hai thừa số đã nằm trong miền nhỏ. Không nhân dữ liệu không giới hạn rồi mới hy vọng kiểm tra được overflow.

Bộ mặc định có ProfileId=None và mảng panel rỗng, vì vậy **cố ý chưa hợp lệ**. Một asset mới tạo phải được người thiết kế cấu hình; không mở lượt mặc định rồi âm thầm dùng một tour khác để che việc quên gán asset.

### 3.3. Luật của mỗi lượt

- Mở lượt thành công cấp RunId dương tăng đơn điệu trên **cùng một model instance**.
- Không mở lượt mới khi lượt hiện tại còn Active.
- Bản luật hiệu lực được copy đúng một lần ở lúc mở. Lệnh nhận panel hoặc gợi ý không đọc lại asset.
- Panel hợp lệ chưa nhận được ghi đúng một lần. Panel lạ hoặc trùng trả false, không đổi tiến độ.
- Gợi ý chỉ dành cho panel hợp lệ chưa nhận, chỉ khi còn Active và chưa hết ngân sách chung.
- Khi nhận đủ panel, pha thành Completed; điểm là CompletionValue trừ số gợi ý đã dùng nhân HintPenalty.
- Đóng lượt Active không trao điểm hoàn thành. Đóng lượt Completed giữ kết quả đã có.
- Close gọi lặp với đúng RunId trả true; nó không xóa lịch sử snapshot của lượt.
- Bắt đầu lượt mới từ Completed hoặc Closed tạo tiến độ rỗng và luật hiệu lực mới.

RunId không bền qua World hoặc process. Hai quầy có thể cùng RunId=1 mà vẫn là hai lượt khác nhau. Hồ sơ phải ghi cả identity của quầy, không dùng RunId một mình để ghép dữ liệu toàn hệ thống.

### 3.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Người thiết kế lưu Data Asset"] --> B["Quầy nhận yêu cầu mở"]
    B --> C{"Context còn hợp lệ"}
    C -->|Không| X["Trả lỗi; không đổi lượt"]
    C -->|Có| D{"Asset tồn tại"}
    D -->|Không| X
    D -->|Có| E["Đọc spec và validation toàn bộ"]
    E --> F{"Spec đạt hợp đồng"}
    F -->|Không| X
    F -->|Có| G{"Model cho mở và còn RunId"}
    G -->|Không| X
    G -->|Có| H["Copy spec; tạo tiến độ riêng"]
    H --> I["Nhận lệnh panel hoặc gợi ý"]
    I --> J{"Đúng RunId và Active"}
    J -->|Không| X
    J -->|Có| K["Validation lệnh rồi cập nhật model"]
    K --> L{"Đủ panel"}
    L -->|Có| M["Completed và tính điểm"]
    L -->|Không| I
    M --> N["View đọc snapshot giá trị"]
```

Sơ đồ chỉ mô tả đường nghiệp vụ đồng bộ của fixture. Không có callback bất đồng bộ, mạng hoặc UI ghi ngược trong khoảng validation–commit.

## 4. Chuẩn bị và danh mục artifact

Mốc thiết kế là một dự án **Unreal Engine 5.6 C++ Blank**, module `GalleryDataLab`, thử Standalone một người. Các hướng dẫn và API bên dưới được ghim 5.6 hoặc 5.5 khi nguồn cung cấp nhánh đó; phải đối chiếu header của engine thực tế trước khi build.

**Mức bằng chứng:** Mã và recipe trong bài chưa được build, chạy PIE, chạy Automation hay đóng gói trong một phiên Unreal thực tế. Tất cả bảng oracle là kỳ vọng. Không có số đo hiệu năng hoặc log runtime đã thu sẵn.

Bảy tệp:

```text
Source/GalleryDataLab/
  GallerySessionDefinition.h
  GallerySessionDefinition.cpp
  GalleryVisitModel.h
  GalleryVisitModel.cpp
  GalleryDataKiosk.h
  GalleryDataKiosk.cpp
  Private/Tests/GalleryVisitModelTest.cpp
```

Đặt sáu tệp đầu theo layout module hiện có và điều chỉnh include path nếu dùng Public/Private. Macro `GALLERYDATALAB_API` phải đổi thành macro module thật nếu project có tên khác. Generated include luôn đứng sau những include khác của header chứa kiểu reflected.

Trong Build.cs của module hiện có, bảo đảm dependency:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Đây là đoạn bổ sung vào module đang tồn tại, không thay toàn bộ file Build.cs được engine tạo. Fixture không yêu cầu UMG, EnhancedInput hoặc editor module vì driver có thể là Level Blueprint và view chỉ đọc struct.

## 5. Sản phẩm mẫu: định nghĩa dùng chung, tiến độ riêng của GalleryDataLab

### 5.1. GallerySessionDefinition.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GallerySessionDefinition.generated.h"

USTRUCT(BlueprintType)
struct GALLERYDATALAB_API FGallerySessionSpec
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour")
    FName ProfileId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour",
        meta = (ClampMin = "1", ClampMax = "1000000"))
    int32 Revision = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour")
    TArray<FName> RequiredPanelIds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour",
        meta = (ClampMin = "0", ClampMax = "5"))
    int32 HintBudget = 2;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour",
        meta = (ClampMin = "0", ClampMax = "1000"))
    int32 CompletionValue = 100;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Tour",
        meta = (ClampMin = "0", ClampMax = "200"))
    int32 HintPenalty = 10;
};

namespace GallerySessionRules
{
    GALLERYDATALAB_API bool ValidateSpec(
        const FGallerySessionSpec& Candidate,
        FString& OutError);
}

UCLASS(BlueprintType)
class GALLERYDATALAB_API UGallerySessionDefinition final
    : public UDataAsset
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintCallable, Category = "Gallery|Definition")
    bool TryReadSpec(
        FGallerySessionSpec& OutSpec,
        FString& OutError) const;

private:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Definition",
        meta = (AllowPrivateAccess = "true"))
    FGallerySessionSpec Spec;
};
```

`EditAnywhere` cho phép biên soạn property trong môi trường Editor phù hợp; `BlueprintReadOnly` không cho graph dùng setter property thông thường. Chúng không làm object bất biến đối với mọi C++ và không phải một hàng rào bảo mật. Bài giữ `Spec` private và không cung cấp API sửa runtime để biểu đạt quyền sửa của thiết kế. [Properties, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

Các `ClampMin/ClampMax` hỗ trợ giao diện chỉnh số; chúng không kiểm tra mảng trùng, ID rỗng hoặc tích ngân sách. Cổng runtime dưới đây vẫn kiểm tra lại dữ liệu thực.

### 5.2. GallerySessionDefinition.cpp

```cpp
#include "GallerySessionDefinition.h"

bool GallerySessionRules::ValidateSpec(
    const FGallerySessionSpec& Candidate,
    FString& OutError)
{
    OutError.Reset();

    if (Candidate.ProfileId.IsNone())
    {
        OutError = TEXT("PROFILE_ID_REQUIRED");
        return false;
    }

    if (Candidate.Revision < 1 || Candidate.Revision > 1000000)
    {
        OutError = TEXT("REVISION_OUT_OF_RANGE");
        return false;
    }

    const int32 Count = Candidate.RequiredPanelIds.Num();
    if (Count < 1 || Count > 8)
    {
        OutError = TEXT("PANEL_COUNT_OUT_OF_RANGE");
        return false;
    }

    TSet<FName> Seen;
    for (const FName PanelId : Candidate.RequiredPanelIds)
    {
        if (PanelId.IsNone())
        {
            OutError = TEXT("PANEL_ID_REQUIRED");
            return false;
        }
        if (Seen.Contains(PanelId))
        {
            OutError = TEXT("DUPLICATE_PANEL_ID");
            return false;
        }
        Seen.Add(PanelId);
    }

    if (Candidate.HintBudget < 0 || Candidate.HintBudget > 5)
    {
        OutError = TEXT("HINT_BUDGET_OUT_OF_RANGE");
        return false;
    }
    if (Candidate.CompletionValue < 0
        || Candidate.CompletionValue > 1000)
    {
        OutError = TEXT("COMPLETION_VALUE_OUT_OF_RANGE");
        return false;
    }
    if (Candidate.HintPenalty < 0 || Candidate.HintPenalty > 200)
    {
        OutError = TEXT("HINT_PENALTY_OUT_OF_RANGE");
        return false;
    }

    const int32 MaximumPenalty =
        Candidate.HintBudget * Candidate.HintPenalty;
    if (MaximumPenalty > Candidate.CompletionValue)
    {
        OutError = TEXT("PENALTY_EXCEEDS_COMPLETION_VALUE");
        return false;
    }

    return true;
}

bool UGallerySessionDefinition::TryReadSpec(
    FGallerySessionSpec& OutSpec,
    FString& OutError) const
{
    OutSpec = FGallerySessionSpec();
    OutError.Reset();

    if (!GallerySessionRules::ValidateSpec(Spec, OutError))
    {
        return false;
    }

    OutSpec = Spec;
    return true;
}
```

Output được reset trước mỗi lần đọc. Nếu caller tái dùng biến `OutSpec`, một lần false không để lại bản spec thành công của lần trước rồi bị sử dụng nhầm. Struct mặc định ở nhánh lỗi vẫn **không hợp lệ**; caller phải xét bool trước, không lấy một trường số mặc định làm chứng cứ tour đã sẵn sàng.

Hàm này không override `IsDataValid`, nên không tuyên bố rằng thao tác Validate Assets trong Content Browser đã gọi các quy tắc của bài. Muốn nối vào hệ Data Validation của Editor, cần adapter và kiểm thử riêng; đừng nhầm tên hàm tự đặt với một hook engine. [Data Validation, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6)

## 6. Model runtime: copy luật, không giữ asset

### 6.1. GalleryVisitModel.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GallerySessionDefinition.h"
#include "GalleryVisitModel.generated.h"

UENUM(BlueprintType)
enum class EGalleryVisitPhase : uint8
{
    Idle,
    Active,
    Completed,
    Closed
};

USTRUCT(BlueprintType)
struct GALLERYDATALAB_API FGalleryVisitSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    int32 RunId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    EGalleryVisitPhase Phase = EGalleryVisitPhase::Idle;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    FGallerySessionSpec AppliedSpec;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    TArray<FName> AcceptedPanelIds;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    int32 HintsUsed = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    int32 CompletionScore = 0;
};

class GALLERYDATALAB_API FGalleryVisitModel
{
public:
    bool TryStart(
        const FGallerySessionSpec& Candidate,
        FString& OutError);

    bool TryAcceptPanel(
        int32 ExpectedRunId,
        FName PanelId,
        FString& OutError);

    bool TryUseHint(
        int32 ExpectedRunId,
        FName PanelId,
        FString& OutError);

    bool TryClose(
        int32 ExpectedRunId,
        FString& OutError);

    FGalleryVisitSnapshot Read() const { return State; }

private:
    bool CheckActive(
        int32 ExpectedRunId,
        FString& OutError) const;

    FGalleryVisitSnapshot State;
    int32 LastIssuedRunId = 0;
};
```

Model không có UObject pointer, không biết asset path, Actor, widget hoặc World. `Read` trả giá trị, vì vậy view không nhận một tham chiếu mutable tới state bên trong. Đây là một lớp C++ native chứa các giá trị reflected; nó không phải UObject và không cần `NewObject`.

`AppliedSpec` nằm trong snapshot để kiểm tra **luật hiệu lực**, không phải để cho UI chỉnh luật. `AcceptedPanelIds` là mảng riêng của state. Data Asset chỉ có danh sách bắt buộc, không có danh sách đã nhận.

### 6.2. GalleryVisitModel.cpp

```cpp
#include "GalleryVisitModel.h"

bool FGalleryVisitModel::TryStart(
    const FGallerySessionSpec& Candidate,
    FString& OutError)
{
    OutError.Reset();

    if (State.Phase == EGalleryVisitPhase::Active)
    {
        OutError = TEXT("ACTIVE_RUN_EXISTS");
        return false;
    }

    if (!GallerySessionRules::ValidateSpec(Candidate, OutError))
    {
        return false;
    }

    if (LastIssuedRunId == MAX_int32)
    {
        OutError = TEXT("RUN_ID_EXHAUSTED");
        return false;
    }

    FGalleryVisitSnapshot Next;
    Next.RunId = LastIssuedRunId + 1;
    Next.Phase = EGalleryVisitPhase::Active;
    Next.AppliedSpec = Candidate;

    State = MoveTemp(Next);
    LastIssuedRunId = State.RunId;
    return true;
}

bool FGalleryVisitModel::CheckActive(
    int32 ExpectedRunId,
    FString& OutError) const
{
    OutError.Reset();

    if (ExpectedRunId <= 0 || ExpectedRunId != State.RunId)
    {
        OutError = TEXT("STALE_OR_WRONG_RUN");
        return false;
    }

    if (State.Phase != EGalleryVisitPhase::Active)
    {
        OutError = TEXT("RUN_NOT_ACTIVE");
        return false;
    }

    return true;
}

bool FGalleryVisitModel::TryAcceptPanel(
    int32 ExpectedRunId,
    FName PanelId,
    FString& OutError)
{
    if (!CheckActive(ExpectedRunId, OutError))
    {
        return false;
    }

    if (PanelId.IsNone()
        || !State.AppliedSpec.RequiredPanelIds.Contains(PanelId))
    {
        OutError = TEXT("UNKNOWN_PANEL");
        return false;
    }

    if (State.AcceptedPanelIds.Contains(PanelId))
    {
        OutError = TEXT("PANEL_ALREADY_ACCEPTED");
        return false;
    }

    State.AcceptedPanelIds.Add(PanelId);

    if (State.AcceptedPanelIds.Num()
        == State.AppliedSpec.RequiredPanelIds.Num())
    {
        State.CompletionScore =
            State.AppliedSpec.CompletionValue
            - State.HintsUsed * State.AppliedSpec.HintPenalty;
        State.Phase = EGalleryVisitPhase::Completed;
    }

    return true;
}

bool FGalleryVisitModel::TryUseHint(
    int32 ExpectedRunId,
    FName PanelId,
    FString& OutError)
{
    if (!CheckActive(ExpectedRunId, OutError))
    {
        return false;
    }

    if (PanelId.IsNone()
        || !State.AppliedSpec.RequiredPanelIds.Contains(PanelId))
    {
        OutError = TEXT("UNKNOWN_PANEL");
        return false;
    }

    if (State.AcceptedPanelIds.Contains(PanelId))
    {
        OutError = TEXT("PANEL_ALREADY_ACCEPTED");
        return false;
    }

    if (State.HintsUsed >= State.AppliedSpec.HintBudget)
    {
        OutError = TEXT("HINT_BUDGET_EXHAUSTED");
        return false;
    }

    ++State.HintsUsed;
    return true;
}

bool FGalleryVisitModel::TryClose(
    int32 ExpectedRunId,
    FString& OutError)
{
    OutError.Reset();

    if (ExpectedRunId <= 0 || ExpectedRunId != State.RunId)
    {
        OutError = TEXT("STALE_OR_WRONG_RUN");
        return false;
    }

    if (State.Phase == EGalleryVisitPhase::Closed)
    {
        return true;
    }

    if (State.Phase != EGalleryVisitPhase::Active
        && State.Phase != EGalleryVisitPhase::Completed)
    {
        OutError = TEXT("NO_CLOSABLE_RUN");
        return false;
    }

    State.Phase = EGalleryVisitPhase::Closed;
    return true;
}
```

### 6.3. Đọc ranh giới copy

Next.AppliedSpec copy luật, Next.AcceptedPanelIds rỗng; mỗi model có State riêng, không static. Hai reference tới cùng Actor vẫn chỉ là một model.

Điểm chỉ tính lúc Completed. Model.TryStart từ chối Active trước validation; Actor phải đọc asset trước khi gọi model nên diagnostic có thể ưu tiên lỗi asset. Cả hai giữ state khi false, không hứa cùng thứ tự lỗi.

## 7. Actor adapter: gán nguồn ở Editor, giữ tiến độ ở instance

### 7.1. GalleryDataKiosk.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryVisitModel.h"
#include "GalleryDataKiosk.generated.h"

USTRUCT(BlueprintType)
struct GALLERYDATALAB_API FGalleryKioskView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Kiosk")
    bool bAvailable = false;

    UPROPERTY(BlueprintReadOnly, Category = "Kiosk")
    FString SourceAssetPath;

    UPROPERTY(BlueprintReadOnly, Category = "Kiosk")
    FGalleryVisitSnapshot Visit;
};

UCLASS()
class GALLERYDATALAB_API AGalleryDataKiosk final : public AActor
{
    GENERATED_BODY()

public:
    AGalleryDataKiosk();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Kiosk")
    bool StartConfigured(FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Kiosk")
    bool TryStartFrom(
        UGallerySessionDefinition* Candidate,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Kiosk")
    bool AcceptPanel(
        int32 ExpectedRunId,
        FName PanelId,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Kiosk")
    bool UseHint(
        int32 ExpectedRunId,
        FName PanelId,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Kiosk")
    bool CloseVisit(
        int32 ExpectedRunId,
        FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery|Kiosk")
    FGalleryKioskView ReadView() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CanUse() const;
    bool CheckContext(FString& OutError) const;

    UPROPERTY(EditInstanceOnly, Category = "Definition")
    TObjectPtr<UGallerySessionDefinition> ConfiguredDefinition;

    FGalleryVisitModel Model;
    FString ActiveSourcePath;
    bool bReady = false;
    bool bEnding = false;
};
```

Trong ca này, chọn asset theo **Actor instance được đặt trong Level**. `EditInstanceOnly` làm người thực hành phải nhìn đúng instance A/B thay vì sửa Class Defaults rồi nghĩ đã ghi đè từng quầy. Không dùng Blueprint con của lớp final để cấu hình asset; kéo lớp native vào Level và gán trong Details.

Actor giữ nguồn bằng property `TObjectPtr`, nhưng model chỉ giữ giá trị. Tham chiếu mạnh trên Actor là một nguồn giữ asset có chủ đích; copy struct không thay cho việc quản lý lifetime khi struct chứa UObject. Bài tránh loại thành viên đó để lập luận copy được gọn. [Object Pointers, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

### 7.2. GalleryDataKiosk.cpp

```cpp
#include "GalleryDataKiosk.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"

AGalleryDataKiosk::AGalleryDataKiosk()
{
    PrimaryActorTick.bCanEverTick = false;

    USceneComponent* SceneRoot =
        CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void AGalleryDataKiosk::BeginPlay()
{
    Super::BeginPlay();
    bEnding = false;
    bReady = true;
}

bool AGalleryDataKiosk::CanUse() const
{
    if (!IsInGameThread())
    {
        return false;
    }
    const UWorld* World = GetWorld();
    return !IsTemplate()
        && bReady
        && !bEnding
        && World != nullptr
        && World->GetNetMode() == NM_Standalone;
}

bool AGalleryDataKiosk::CheckContext(FString& OutError) const
{
    OutError.Reset();
    if (!CanUse())
    {
        OutError = TEXT("KIOSK_CONTEXT_UNAVAILABLE");
        return false;
    }
    return true;
}

bool AGalleryDataKiosk::StartConfigured(FString& OutError)
{
    return TryStartFrom(ConfiguredDefinition.Get(), OutError);
}

bool AGalleryDataKiosk::TryStartFrom(
    UGallerySessionDefinition* Candidate,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (!IsValid(Candidate))
    {
        OutError = TEXT("MISSING_DEFINITION");
        return false;
    }

    FGallerySessionSpec NewSpec;
    if (!Candidate->TryReadSpec(NewSpec, OutError))
    {
        return false;
    }

    if (!Model.TryStart(NewSpec, OutError))
    {
        return false;
    }

    ActiveSourcePath = Candidate->GetPathName();
    return true;
}

bool AGalleryDataKiosk::AcceptPanel(
    int32 ExpectedRunId,
    FName PanelId,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }
    return Model.TryAcceptPanel(ExpectedRunId, PanelId, OutError);
}

bool AGalleryDataKiosk::UseHint(
    int32 ExpectedRunId,
    FName PanelId,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }
    return Model.TryUseHint(ExpectedRunId, PanelId, OutError);
}

bool AGalleryDataKiosk::CloseVisit(
    int32 ExpectedRunId,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }
    return Model.TryClose(ExpectedRunId, OutError);
}

FGalleryKioskView AGalleryDataKiosk::ReadView() const
{
    FGalleryKioskView View;
    if (!CanUse())
    {
        return View;
    }

    View.bAvailable = true;
    View.SourceAssetPath = ActiveSourcePath;
    View.Visit = Model.Read();
    return View;
}

void AGalleryDataKiosk::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEnding = true;
    bReady = false;

    const int32 CurrentRunId = Model.Read().RunId;
    if (CurrentRunId > 0)
    {
        FString IgnoredError;
        Model.TryClose(CurrentRunId, IgnoredError);
    }

    ActiveSourcePath.Reset();
    Super::EndPlay(EndPlayReason);
}
```

### 7.3. Giới hạn của adapter

TryStartFrom đọc đồng bộ rồi giữ spec giá trị và chuỗi provenance, không nhận ownership Candidate. ConfiguredDefinition vẫn có thể giữ asset Intro dù lượt hiện dùng Compact; Close không là unload hay ép GC.

Guard khóa Standalone, không cung cấp mạng/RPC. Caller chỉ gọi qua Actor hợp lệ trên game thread; ReadView không dò địa chỉ stale. EndPlay thu quyền dùng, còn snapshot đã copy chỉ là dữ liệu lịch sử.

## 8. Model test: bằng chứng nào không cần asset?

### 8.1. GalleryVisitModelTest.cpp

Đoạn test sau được thiết kế cho Unreal Simple Automation Test trong cấu hình có `WITH_DEV_AUTOMATION_TESTS`. Nó dùng model thật, không viết một phép tính điểm khác rồi gọi đó là kiểm chứng model. Framework và macro được Epic hướng dẫn trong tài liệu C++ Tests. [Write C++ Tests, Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

```cpp
#include "GalleryVisitModel.h"

#if WITH_DEV_AUTOMATION_TESTS

#include "Misc/AutomationTest.h"

namespace GalleryVisitTest
{
    static FGallerySessionSpec MakeIntro()
    {
        FGallerySessionSpec Spec;
        Spec.ProfileId = FName(TEXT("INTRO"));
        Spec.Revision = 1;
        Spec.RequiredPanelIds = {
            FName(TEXT("GLASS")),
            FName(TEXT("TEXTILE")),
            FName(TEXT("CERAMIC"))
        };
        Spec.HintBudget = 2;
        Spec.CompletionValue = 100;
        Spec.HintPenalty = 10;
        return Spec;
    }

    static FGallerySessionSpec MakeCompact()
    {
        FGallerySessionSpec Spec;
        Spec.ProfileId = FName(TEXT("COMPACT"));
        Spec.Revision = 2;
        Spec.RequiredPanelIds = {
            FName(TEXT("WOOD")),
            FName(TEXT("PAPER"))
        };
        Spec.HintBudget = 1;
        Spec.CompletionValue = 60;
        Spec.HintPenalty = 15;
        return Spec;
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryVisitValueContractTest,
    "GalleryData.ValueDefinitionAndInstanceState",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryVisitValueContractTest::RunTest(
    const FString& Parameters)
{
    FString Error;
    FGalleryVisitModel A;
    FGalleryVisitModel B;
    FGallerySessionSpec SharedInput = GalleryVisitTest::MakeIntro();

    const bool bAStarted = A.TryStart(SharedInput, Error);
    TestTrue(TEXT("A starts"), bAStarted);
    const bool bBStarted = B.TryStart(SharedInput, Error);
    TestTrue(TEXT("B starts"), bBStarted);
    if (!bAStarted || !bBStarted)
    {
        return false;
    }

    const int32 ARun = A.Read().RunId;
    const int32 BRun = B.Read().RunId;
    TestEqual(TEXT("A first run"), ARun, 1);
    TestEqual(TEXT("B first run"), BRun, 1);

    SharedInput.HintBudget = 0;
    SharedInput.RequiredPanelIds.Reset();
    TestEqual(TEXT("A copied hint budget"),
        A.Read().AppliedSpec.HintBudget, 2);
    TestEqual(TEXT("B copied required list"),
        B.Read().AppliedSpec.RequiredPanelIds.Num(), 3);

    TestTrue(TEXT("A uses one hint"),
        A.TryUseHint(ARun, FName(TEXT("GLASS")), Error));
    TestTrue(TEXT("A accepts GLASS"),
        A.TryAcceptPanel(ARun, FName(TEXT("GLASS")), Error));
    TestFalse(TEXT("A rejects duplicate"),
        A.TryAcceptPanel(ARun, FName(TEXT("GLASS")), Error));
    TestEqual(TEXT("Duplicate diagnostic"),
        Error, FString(TEXT("PANEL_ALREADY_ACCEPTED")));
    TestFalse(TEXT("A cannot hint accepted panel"),
        A.TryUseHint(ARun, FName(TEXT("GLASS")), Error));

    TestEqual(TEXT("B has no hints"), B.Read().HintsUsed, 0);
    TestEqual(TEXT("B has no accepted panels"),
        B.Read().AcceptedPanelIds.Num(), 0);

    TestTrue(TEXT("A accepts TEXTILE"),
        A.TryAcceptPanel(ARun, FName(TEXT("TEXTILE")), Error));
    TestTrue(TEXT("A accepts CERAMIC"),
        A.TryAcceptPanel(ARun, FName(TEXT("CERAMIC")), Error));
    TestTrue(TEXT("A completed"),
        A.Read().Phase == EGalleryVisitPhase::Completed);
    TestEqual(TEXT("A score"), A.Read().CompletionScore, 90);
    TestTrue(TEXT("B still active"),
        B.Read().Phase == EGalleryVisitPhase::Active);

    for (const FName Id : GalleryVisitTest::MakeIntro().RequiredPanelIds)
    {
        TestTrue(TEXT("B accepts required panel"),
            B.TryAcceptPanel(BRun, Id, Error));
    }
    TestEqual(TEXT("B completes without hints"),
        B.Read().CompletionScore, 100);

    FGallerySessionSpec Invalid = GalleryVisitTest::MakeCompact();
    Invalid.HintBudget = 5;
    Invalid.HintPenalty = 30;
    TestFalse(TEXT("Invalid cross-field restart rejected"),
        A.TryStart(Invalid, Error));
    TestEqual(TEXT("Cross-field diagnostic"), Error,
        FString(TEXT("PENALTY_EXCEEDS_COMPLETION_VALUE")));
    TestEqual(TEXT("Rejected start preserves run"),
        A.Read().RunId, ARun);
    TestEqual(TEXT("Rejected start preserves result"),
        A.Read().CompletionScore, 90);

    TestTrue(TEXT("A starts Compact"),
        A.TryStart(GalleryVisitTest::MakeCompact(), Error));
    const int32 ARun2 = A.Read().RunId;
    TestEqual(TEXT("A new run"), ARun2, 2);
    TestEqual(TEXT("A new run has no panels"),
        A.Read().AcceptedPanelIds.Num(), 0);
    TestEqual(TEXT("A new profile"), A.Read().AppliedSpec.ProfileId,
        FName(TEXT("COMPACT")));

    TestFalse(TEXT("A rejects stale token"),
        A.TryAcceptPanel(ARun, FName(TEXT("WOOD")), Error));
    TestTrue(TEXT("A gets Compact hint"),
        A.TryUseHint(ARun2, FName(TEXT("WOOD")), Error));
    TestFalse(TEXT("Compact budget exhausted"),
        A.TryUseHint(ARun2, FName(TEXT("PAPER")), Error));
    TestTrue(TEXT("A accepts WOOD"),
        A.TryAcceptPanel(ARun2, FName(TEXT("WOOD")), Error));
    TestTrue(TEXT("A accepts PAPER"),
        A.TryAcceptPanel(ARun2, FName(TEXT("PAPER")), Error));
    TestEqual(TEXT("Compact score"), A.Read().CompletionScore, 45);

    TestTrue(TEXT("Close completed"),
        A.TryClose(ARun2, Error));
    TestTrue(TEXT("Close is repeatable"),
        A.TryClose(ARun2, Error));
    TestEqual(TEXT("Close preserves completed score"),
        A.Read().CompletionScore, 45);
    TestFalse(TEXT("Closed run rejects write"),
        A.TryAcceptPanel(ARun2, FName(TEXT("WOOD")), Error));

    FGalleryVisitSnapshot Detached = B.Read();
    Detached.AcceptedPanelIds.Reset();
    Detached.AppliedSpec.CompletionValue = 0;
    TestEqual(TEXT("Detached view does not clear B"),
        B.Read().AcceptedPanelIds.Num(), 3);
    TestEqual(TEXT("Detached view does not rewrite B spec"),
        B.Read().AppliedSpec.CompletionValue, 100);

    return true;
}

#endif
```

### 8.2. Phạm vi bằng chứng

Test sửa biến SharedInput sau khi hai model đã copy, không tạo Data Asset/Actor. EditorContext không chứng minh headless, packaged hoặc phần cứng. TestTrue/TestEqual vẫn ghi lỗi dù cuối RunTest return true.

Hiện test **NOT RUN**. Sau build, tìm GalleryData.ValueDefinitionAndInstanceState và giữ assertion/log thật; không thấy test thì dừng ở đăng ký/module/configuration, chưa kết luận về luật.

## 9. Tạo asset và nối driver trong Editor

### 9.1. Biên soạn ba định nghĩa

Sau khi native build đạt, tạo Data Asset từ lớp GallerySessionDefinition trong Content Browser, không tạo Blueprint Class cùng tên. Tạo DA_Tour_Intro và DA_Tour_Compact, điền đủ bảng mục 3.1 và lưu.

Duplicate Intro thành DA_Tour_InvalidCross: giữ ba panel, đặt HintBudget=5, HintPenalty=30, CompletionValue=100. Từng số qua clamp nhưng tổng mức trừ tối đa150 phải bị từ chối. Ghi asset path thực và trạng thái đã lưu.

TryReadSpec có thể được gọi từ driver để kiểm tra cổng dữ liệu trước mở lượt. Không dùng kết quả Editor này thay cook/packaged: mẫu chưa cung cấp quy tắc Asset Manager hoặc kết quả chạy output phân phối.

### 9.2. Hai quầy thật cùng trỏ một asset

Trong map L_GalleryData, đặt hai **native** GalleryDataKiosk, label Kiosk_A/B; cả hai ConfiguredDefinition trỏ đúng cùng DA_Tour_Intro. Lớp final nên không tạo Blueprint con; chỉnh property trên instance đặt trong Level.

Level Blueprint giữ reference A/B, ticket SavedRunA/B và asset Compact/InvalidCross. Không giữ tiến độ thay model. Không cần mesh/widget để nghiệm thu luật.

Tạo LogPair(Stage): gọi ReadView A/B, lưu mỗi output vào biến tạm một lần rồi Break struct để in Available, SourceAssetPath, RunId, Phase, ProfileId/Revision, required/accepted, hints và score. Mỗi lệnh phải in bool/error ngay trước lệnh sau ghi đè biến Error.

Ví dụ dưới là **định dạng/kỳ vọng**, không phải log engine:

```text
S03 A: Source=<path thực> Run=1 Phase=Active
Profile=INTRO Revision=1 Required=3 Accepted=1 Hints=1 Score=0
CommandAccepted=0 Error=PANEL_ALREADY_ACCEPTED
```

Accepted=1 là state hiện có; CommandAccepted=0 nói lệnh trùng vừa bị chặn.

### 9.3. Recipe bàn phím của ca thử

Kích từng bước sau khi ReadView A/B báo available; không dùng Delay cố định để đoán BeginPlay. Lưu ticket chỉ khi Start thành công.

| Phím | Lời gọi tuần tự, mỗi lệnh ghi bool/error |
| --- | --- |
| 1 | StartConfigured A rồi B; lưu SavedRunA/B sau từng lần đạt |
| 2 | A UseHint GLASS với SavedRunA |
| 3 | A Accept GLASS, gọi lại GLASS để thử trùng |
| 4 | A Accept TEXTILE |
| 5 | A Accept CERAMIC |
| 6 | B Accept GLASS, TEXTILE, CERAMIC; ghi từng kết quả |
| 7 | A TryStartFrom Compact; khi true lưu SavedRunA2 |
| 8 | A hint WOOD, hint PAPER, nhận WOOD rồi PAPER bằng SavedRunA2 |
| 9 | A TryStartFrom InvalidCross; false thì không ghi đè ticket |
| C | A CloseVisit bằng ticket hiện hành, rồi LogPair |

Gọi LogPair sau mỗi bước. Bấm1 lại khi Active không tự Close/Start để che lỗi. Nếu A mở được mà B lỗi, dừng baseline: hai lệnh không là transaction rollback chung. Giữ snapshot/lỗi, sửa cấu hình rồi mở lượt thử mới.

Widget tùy chọn chỉ đọc ReadView, không tăng Accepted hoặc tính rồi ghi điểm từ Tick/OnPaint. Đường dẫn logger phải lấy từ view, không hard-code Intro để che gán nhầm nguồn.

## 10. Ma trận nghiệm thu: cùng asset, hai tiến độ

### 10.1. Baseline A/B dùng chung Intro

Bắt đầu một phiên sạch; hai Actor đã available nhưng chưa Start. RunA và RunB chỉ được lưu sau Start thành công. Các giá trị dưới đây là **oracle cần đối chiếu**, không phải kết quả đã quan sát.

| Mốc | Thao tác | A: pha / accepted / hints / score | B: pha / accepted / hints / score |
| --- | --- | --- | --- |
| S00 | Trước Start | Idle / 0 / 0 / 0 | Idle / 0 / 0 / 0 |
| S01 | Start A và B đạt | Active / 0 / 0 / 0 | Active / 0 / 0 / 0 |
| S02 | A hint GLASS đạt | Active / 0 / 1 / 0 | Active / 0 / 0 / 0 |
| S03 | A nhận GLASS; nhận lại bị từ chối | Active / 1 / 1 / 0 | Active / 0 / 0 / 0 |
| S04 | A nhận TEXTILE | Active / 2 / 1 / 0 | Active / 0 / 0 / 0 |
| S05 | A nhận CERAMIC | Completed / 3 / 1 / 90 | Active / 0 / 0 / 0 |
| S06 | B nhận đủ ba panel, không hint | Completed / 3 / 1 / 90 | Completed / 3 / 0 / 100 |
| S07 | A mở Compact thành công | Active / 0 / 0 / 0 | Completed / 3 / 0 / 100 |
| S08 | A hint WOOD, hint PAPER bị hết budget, nhận WOOD/PAPER | Completed / 2 / 1 / 45 | Completed / 3 / 0 / 100 |
| S09 | A mở InvalidCross bị từ chối | Completed / 2 / 1 / 45 | Completed / 3 / 0 / 100 |
| S10 | Đóng A đúng ticket, gọi đóng lặp | Closed / 2 / 1 / 45 | Completed / 3 / 0 / 100 |

S01: A và B đều có RunId=1 trong model riêng; đường dẫn nguồn giống nhau, Profile INTRO/Revision1. S07: A thành RunId=2 với COMPACT/Revision2; B vẫn INTRO/Revision1, RunId=1. S09 phải giữ đủ dữ liệu đã chấp nhận của A, không chỉ riêng score.

Một ảnh hai quầy hiện cùng score=0 ở S01 không chứng minh độc lập. **Phép phân biệt là A thay đổi trong khi B vẫn giữ state của nó**, đồng thời nguồn định nghĩa của cả hai được ghi rõ.

### 10.2. Các ca độc lập không cộng dồn

Mỗi ca dưới dùng model/Actor mới hoặc ghi rõ precondition; không lấy HintsUsed của baseline rồi áp oracle cho ca mới.

| Ca | Precondition và đầu vào | Kỳ vọng và phạm vi |
| --- | --- | --- |
| V01 | Quầy mới, ConfiguredDefinition None | StartConfigured false/MISSING_DEFINITION, vẫn Idle, path rỗng |
| V02 | Asset mới chưa điền ProfileId | Cổng đọc false/PROFILE_ID_REQUIRED; không tự dùng Intro |
| V03 | RequiredPanelIds rỗng | false/PANEL_COUNT_OUT_OF_RANGE |
| V04 | Mảng GLASS, GLASS | false/DUPLICATE_PANEL_ID, không đổi thành một phần tử để hợp thức hóa |
| V05 | Mảng GLASS, None | false/PANEL_ID_REQUIRED |
| V06 | InvalidCross, từng số trong clamp | false/PENALTY_EXCEEDS_COMPLETION_VALUE |
| V07 | Model harness với Revision=0 | false/REVISION_OUT_OF_RANGE; đây là ca native, không cần ép Details nhận số ngoài clamp |
| V08 | Intro Active, gọi panel DOOR | false/UNKNOWN_PANEL, accepted/hints/phase không đổi |
| V09 | Intro Active, hint cùng GLASS ba lần khi chưa nhận GLASS | Hai lần đầu true; lần ba false/HINT_BUDGET_EXHAUSTED; hints=2 |
| V10 | Intro Active, đã nhận GLASS | Hint GLASS false/PANEL_ALREADY_ACCEPTED, không tiêu budget |
| V11 | Intro Completed rồi Accept lại GLASS | false/RUN_NOT_ACTIVE, khác diagnostic trùng ở lượt còn Active |
| V12 | Intro Active mới, Close rồi Accept | Closed, score0; Accept false/RUN_NOT_ACTIVE |
| V13 | A Run2 Compact; gửi ticket Run1 và WOOD | false/STALE_OR_WRONG_RUN, không ảnh hưởng Run2 |
| V14 | Quầy chạy ngoài Standalone | KIOSK_CONTEXT_UNAVAILABLE; chưa kiểm chứng chất lượng replication |
| V15 | ReadView sau nguồn đã EndPlay qua tuyến caller hợp lệ | View không được coi là nguồn hiện hành; không dereference Actor stale để dựng ca |
| V16 | Hai asset khác nhau có ProfileId INTRO/Revision1 nhưng số khác | Cổng này không kiểm tra duy nhất toàn project; cần rule catalog riêng nếu sản phẩm yêu cầu |

Ca V16 quan trọng khi dùng ID làm khóa trong SaveGame. Bài không cung cấp registry hay migration. Một chuỗi tên đúng định dạng không đủ làm định danh toàn cục đáng tin cậy.

### 10.3. Phiếu chứng cứ hiện tại

```json
{
  "fixture": "GalleryDataLab",
  "targetEngine": "5.6",
  "observedEnginePatchBuild": null,
  "evidence": {
    "nativeBuildAndUht": "NOT RUN",
    "modelAutomation": "NOT RUN",
    "assetReadValidation": "NOT RUN",
    "sharedAssetTwoActors": "NOT RUN",
    "runtimeRejectionCases": "NOT RUN",
    "packagedContent": "NOT RUN"
  },
  "observedSnapshots": []
}
```

Không đổi null thành một phiên bản engine tưởng tượng. Chỉ điền observed sau khi có phiên thực; ghi version, configuration, map, asset paths, quầy và ticket của cùng lượt. Model test đạt không điền thay cho sharedAssetTwoActors hoặc packagedContent.

### 10.4. Cổng nghiệm thu của đúng bộ định nghĩa và binary

Bộ đầu ra không chỉ là bảy tệp source: cần module đã tích hợp, ba Data Asset đã lưu, hai native Actor khác nhau cùng trỏ Intro, driver của mục 9 và hồ sơ S/V của đúng phiên. Ghi engine patch/build, target/configuration, map, asset paths và identity quầy trước khi đối chiếu. Các cổng sau hiện đều **NOT RUN**; phiếu JSON ở trên không chứa kết quả thực thi.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler nhận đúng bảy tệp, macro/dependency và binary tương ứng source | NOT RUN |
| Model độc lập | Tên test được đăng ký, kết quả từng assertion, phép sửa SharedInput sau copy và state A/B | NOT RUN |
| Asset và validation | Path/nội dung Intro, Compact, InvalidCross; bool/error của TryReadSpec đúng asset | NOT RUN |
| Hai quầy dùng chung | Source path cùng nhau nhưng identity khác; S02–S06 cho thấy A đổi mà B không đổi, sau đó B hoàn thành riêng | NOT RUN |
| Từ chối và vòng đời | S09 trước thao tác bù, ticket cũ, hint hết budget, Close lặp và nguồn không còn available theo từng ca | NOT RUN |
| Nội dung phân phối | Cấu hình output mới, asset được chứa trong output và hành vi của đúng bản packaged | NOT RUN |

Build lỗi thì dừng trước các cổng runtime, giữ lỗi đầu tiên; không dùng binary cũ để điền kết quả source mới. Test model chỉ dùng giá trị native nên chưa kiểm chứng asset được lưu, property gán trên Actor hoặc cook. Ngược lại, một ảnh hai quầy có score bằng nhau cũng không thay các assertion về copy. Chưa có output packaged thì giữ cổng cuối NOT RUN dù PIE đã đạt.

Nếu S09 lệch, lưu snapshot và diagnostic ngay sau false trước khi Close hoặc Start lại; các thao tác tiếp theo làm thay đổi ca. Nếu chưa có tuyến caller hợp lệ để quan sát V15 thì không dựng bằng việc dereference địa chỉ Actor cũ. Khi một cổng chưa đủ điều kiện, ghi chưa thực hiện thay vì sửa oracle để khớp trạng thái cuối.

## 11. Quyết định thiết kế và đánh đổi

1. **Chụp spec khi Start:** luật của một lượt ổn định; đổi lại cần copy và không tự hot reload. Với tối đa tám FName, ưu tiên tính rõ ràng; chưa có đo đạc hiệu năng.
2. **Validation trước commit:** từ chối bộ số mâu thuẫn thay vì tự clamp budget. Một lần Start lỗi giữ kết quả cũ và SourceAssetPath vì chúng chỉ đổi sau khi model nhận.
3. **State riêng, định nghĩa chia sẻ:** A/B có cùng nguồn nhưng tiến độ độc lập. Điều này không bảo đảm toàn engine cấm sửa asset; C++/utility khác vẫn phải tuân hợp đồng.
4. **Snapshot chỉ là giá trị:** chưa có SaveGame hoặc migration. SourceAssetPath là provenance, không là khóa bền tự tải nội dung; đổi tên/di chuyển asset cần chính sách riêng.
5. **Schema hữu hạn:** ca hỗ trợ tập panel, budget chung và điểm cuối. Thứ tự, timeout hoặc nhánh mục tiêu là đổi schema/thuật toán, không phải chỉ thêm một chuỗi cấu hình.

Muốn hot reload Active phải định nghĩa lại ý nghĩa panel đã nhận, hint đã tiêu, revision và ticket cũ. Muốn struct chứa mesh/object phải quản lý reference/instance riêng; copy không clone mục tiêu. Không tự mở rộng các khả năng ấy trong fixture này.

### 11.1. Bàn giao ca đầu-cuối và nhánh ngoại lệ

Baseline nhận Intro có ba panel, budget 2, value 100 và penalty 10. A dùng một hint rồi hoàn thành được score 90 trong khi B chưa đổi; B hoàn thành không hint được 100. Sau đó chỉ A mở Compact, dùng một hint, bị từ chối hint thứ hai và hoàn thành được 45; A mở InvalidCross thất bại phải giữ Compact Run2 cùng kết quả. Sau Close lặp, A là Closed/2/1/45, B vẫn Completed/3/0/100. Đây là oracle nối S00–S10, không phải log hoặc asset engine đã được tạo sẵn.

Năm lựa chọn trên phải đi cùng nhau: chia sẻ định nghĩa không đủ nếu model cũng dùng chung; copy spec không đủ nếu lệnh sau vẫn đọc nguồn; validation không đủ nếu driver ghi provenance trước commit. Snapshot làm view không có setter vào model nhưng không là SaveGame. Schema hữu hạn giữ ca có thể kiểm tra, đổi lại không mô tả tour có thứ tự hoặc nhánh. Mỗi mở rộng cần thay hợp đồng và ca tương ứng, không chỉ thêm trường trong widget.

**Từ chối ở tầng nào phải ghi ở tầng ấy:** Trong model, Active được kiểm tra trước Candidate; trong Actor, context và asset được đọc trước lời gọi model. Vì vậy cùng một lần bấm Start sai có thể bị chặn ở MISSING_DEFINITION hoặc lỗi dữ liệu trước khi tới ACTIVE_RUN_EXISTS. Không sửa thứ tự expected của model để khớp ca adapter khác. Mọi nhánh Start false hiện có đều chưa công bố SourceAssetPath mới hay cấp RunId mới; muốn chứng minh cần đọc cả snapshot và path của cùng quầy ngay sau lệnh.

**Giới hạn của kết thúc và quyền dùng:** Close đúng ticket giữ nội dung kết quả nhưng đổi phase thành Closed; EndPlay còn thu bAvailable và xóa provenance của adapter. Close không trả lời asset đã unload chưa: ConfiguredDefinition vẫn là nguồn giữ được khai báo, còn ActiveSourcePath chỉ là chuỗi. TryStartFrom với Compact cũng không tự sửa ConfiguredDefinition, nên một StartConfigured về sau vẫn đọc nguồn đã gán trên instance. Caller phải phân biệt nguồn cấu hình, nguồn của lượt đã nhận và quyền dùng Actor hiện hành.

Hai RunId bằng nhau không phải cơ chế phân quyền giữa quầy: API nhận số không tự chứng minh ticket đến từ đúng A hay B. Driver phải giữ reference quầy và ticket như một cặp trong cùng lifecycle. Các giới hạn này được đọc từ mã và đặc tả, **chưa có bằng chứng runtime** về bất kỳ nhánh nào.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân/hệ quả | Cách sửa |
| --- | --- | --- |
| A làm B tăng tiến độ | State nằm trong asset/static hoặc hai biến cùng trỏ một Actor | Kiểm tra identity, dùng model riêng |
| Số đều trong clamp nhưng luật sai | Metadata không xét invariant chéo | ValidateSpec trước copy |
| Thiếu asset vẫn chạy | Fallback ngầm che lỗi | Giữ MISSING_DEFINITION và dừng baseline |
| Chỉnh asset làm lượt cũ đổi luật | Mỗi lệnh đọc lại nguồn | Đọc AppliedSpec của lượt |
| Start lỗi nhưng nguồn hiển thị đổi | Path ghi trước commit | Chỉ ghi sau Model.TryStart đạt |
| OutSpec lỗi vẫn được dùng | Caller bỏ qua bool/output cũ | Reset output và chỉ dùng khi true |
| Completed báo lỗi khác duplicate Active | Caller bỏ qua pha | Ghi phase/error cùng lần gọi |
| Hai RunId=1 bị ghép thành một lượt | Token bị dùng ngoài scope | Ghi identity quầy+RunId |
| Copy struct được gọi là clone UObject | Pointer copy vẫn chung đích | Phân tích thành viên và owner |
| Model test xanh bị báo packaged đạt | Trộn các mức bằng chứng | Thu cổng asset/output riêng |
| TryReadSpec không chạy qua Validate Assets | Chưa có hook Editor | Không nhận tích hợp IsDataValid chưa viết |
| UI tự tăng điểm | View trở thành nguồn ghi thứ hai | Chỉ đọc snapshot |
| Driver tự Close/Start sau false | Thao tác bù che hậu điều kiện | Chụp lỗi/snapshot trước bù |


## 13. Bài thực hành độc lập

### Bài 1. Phân loại trường và nơi ghi

Một tour nghe nhạc có `RequiredTracks`, `HintBudget`, `VolumePreference`, `TracksAccepted`, `CurrentRunId`, `CompletionValue`, `SubtitleText` và `LastError`.

Phân loại từng trường theo định nghĩa thiết kế, tiến độ lượt, lựa chọn người dùng hoặc diagnostic. Nêu một cặp trường không được đặt chung chỉ vì đều được widget hiển thị. Không cần triển khai âm thanh.

### Bài 2. Validation số riêng và bất biến chéo

Một Candidate có bốn panel duy nhất, HintBudget=3, CompletionValue=50, HintPenalty=20; các trường khác hợp lệ. Nó qua giới hạn số riêng không? Có được mở không? Đề xuất hai bộ số sửa khác nhau, ghi ý nghĩa thiết kế thay vì tự clamp.

### Bài 3. Hai quầy, một bộ luật mới

Hai model A/B mới cùng mở cấu hình `TOUR_C`: required={A,B,C,D}, budget2, value80, penalty15. A dùng hai hint cho C trước khi nhận C, sau đó nhận đủ bốn panel. B không dùng hint, mới nhận A và B.

Tính pha, accepted, hints và score của từng model. Sau đó B Close đúng ticket. Nêu trường nào của A được phép đổi vì thao tác này.

### Bài 4. Một bản sửa làm hỏng snapshot

Một đồng đội muốn bỏ AppliedSpec để tiết kiệm copy; mọi lệnh đọc `ConfiguredDefinition` của Actor. Trong lượt đã nhận GLASS/TEXTILE, người thiết kế đổi asset sang required={WOOD,PAPER}. Nêu ít nhất ba câu hỏi chưa được định nghĩa. Đề xuất cách giữ hợp đồng cũ mà không thêm hot reload.

### Bài 5. Từ chối và bằng chứng

A đã Completed Intro score90. Driver gọi TryStartFrom với InvalidCross, nhận false rồi lập tức Close và Start Intro lại; UI cuối hiển thị Active0/0. Người thử báo “asset lỗi bị chặn và kết quả cũ được giữ”.

Chỉ ra kết luận nào chưa có chứng cứ, snapshot cần ghi ở mốc nào và vì sao ảnh cuối không chứng minh hậu điều kiện giữ kết quả.

### Bài 6. Mở rộng schema có UObject reference

Spec được thêm `TObjectPtr<UTexture2D> Thumbnail`. Một view copy snapshot rồi gọi API sửa texture dùng chung để đổi màu riêng cho A.

Vì sao copy struct không tạo một texture riêng? Những loại dữ liệu nào nên chỉ dùng để đọc, và trạng thái trình bày riêng nên thuộc chủ thể nào? Chỉ mô tả thiết kế; không cần viết công cụ sửa asset.

## 14. Câu hỏi tự kiểm tra

1. USTRUCT có tự tạo một asset instance trong Content Browser không?
2. Hai Actor cùng trỏ DA_Tour_Intro có bắt buộc dùng chung AcceptedPanelIds không?
3. BlueprintReadOnly có làm mọi C++ không thể sửa dữ liệu không?
4. Vì sao validation vẫn cần dù mọi field số đã có ClampMin/ClampMax?
5. AppliedSpec được chụp khi nào, và actor đọc lại asset ở mỗi AcceptPanel không?
6. CompletionScore=0 lúc Active có đủ để kết luận người chơi hoàn thành không có điểm không?
7. Hai model đều RunId=1 có chứng minh một ticket dùng được cho cả hai không?
8. SourceAssetPath là provenance hay một bảo đảm định danh bền và tự tải asset?
9. TryReadSpec của bài có tự chạy khi dùng menu Validate Assets không?
10. Automation của model đạt có chứng minh hai Actor thật dùng chung asset vẫn độc lập và packaged có đủ nội dung không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** RequiredTracks, HintBudget, CompletionValue thuộc định nghĩa; TracksAccepted/CurrentRunId thuộc lượt; VolumePreference thuộc lựa chọn người dùng; LastError là diagnostic. SubtitleText cần xác định theo tour hay track nhưng là nội dung trình bày, không phải tiến độ. Widget cùng hiển thị budget và accepted không làm chúng chung owner.

**Bài 2.** Số riêng hợp lệ nhưng 3×20=60>50 nên bị từ chối. Giảm budget2 cho mức trừ tối đa40, hoặc tăng value60 để giữ ba hint/penalty20. Hai quyết định nội dung khác nhau, không để code tự clamp.

**Bài 3.** A Completed/4/2/50; B Active/2/0/0. Close B thành Closed/2/0/0, không được đổi trường nào của A. Score0 khi Active chưa là điểm hoàn thành.

**Bài 4.** Chưa định nghĩa panel cũ có còn tính, hint đã tiêu theo budget nào, revision hiển thị là gì và ticket cũ còn hợp lệ không. Giữ snapshot luật của lượt, chỉ đọc nguồn mới lúc Start. Tối ưu copy cần bằng chứng và thiết kế immutable version riêng.

**Bài 5.** Cần snapshot ngay sau false: RunId/phase/profile/revision/accepted/hints/score/path phải như trước. Close/Start là ca mới có side effect; ảnh Active cuối không chứng minh hậu điều kiện của lệnh lỗi.

**Bài 6.** Copy reference không clone texture. Thumbnail là nguồn đọc; tint/lựa chọn hoặc object trình bày riêng do A quản lý. Không suy từ struct copy rằng tài nguyên GPU độc lập hay được phép sửa asset dùng chung.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không; struct mô tả giá trị, lớp/instance DataAsset giải quyết lưu asset.
2. Không; accepted nằm trong model riêng.
3. Không; C++/utility vẫn phải tôn trọng hợp đồng.
4. Metadata hỗ trợ Editor, không thay invariant chéo/mảng/dữ liệu native.
5. Khi TryStart thành công; Accept chỉ đọc State.AppliedSpec.
6. Không; phải xét phase, Active chưa trao kết quả.
7. Không; ticket cần cùng identity và lifecycle model.
8. Chỉ provenance, không tự load hoặc migration.
9. Không; chưa override IsDataValid/đăng ký validator.
10. Không; test không tạo hai Actor hoặc packaged output, cần cổng riêng.

</details>


## 16. Checklist nghiệm thu và bàn giao

- [ ] Phân biệt được lớp native, asset instance và Actor instance của cùng ca.
- [ ] Có hai quầy khác nhau trỏ chính cùng một Intro asset path.
- [ ] Không đặt accepted/hints/run vào Data Asset hoặc biến static.
- [ ] Mỗi Candidate đi qua validation đủ miền riêng, mảng và ràng buộc chéo.
- [ ] Caller xét bool trước dùng OutSpec; nhánh false không dùng giá trị mặc định như tour hợp lệ.
- [ ] Mở lượt copy spec và reset tiến độ đúng instance, không tự đọc lại nguồn mỗi lệnh.
- [ ] Baseline A thay đổi trong khi B giữ state được ghi ở đúng các mốc.
- [ ] Có chứng cứ riêng cho trùng panel, hết hint và ticket cũ.
- [ ] Lần mở asset lỗi được chụp trước mọi thao tác bù/Close/Start.
- [ ] View chỉ đọc, không tính rồi ghi điểm vào model hoặc định nghĩa.
- [ ] Phân biệt copy giá trị không có UObject với copy struct chứa reference.
- [ ] Không nhận SaveGame, Asset Manager, mạng hoặc hot reload như khả năng đã có.
- [ ] Ghi engine/configuration/asset paths và giữ NOT RUN cho cổng chưa thực thi.
- [ ] Dừng ở lỗi build/UHT đầu tiên trước khi nhận ca runtime đạt.
- [ ] Không lấy Model Automation thay bằng chứng hai Actor hoặc packaged output.

GalleryDataLab, các tên tour, luật panel/gợi ý, bộ mã, oracle và bài tập là thiết kế học tập riêng. Tài liệu Epic hỗ trợ đối chiếu hợp đồng engine; chúng không thay cho build, test hoặc quan sát của đúng project và phiên bản engine đang dùng.

## 17. Tài liệu tham khảo chính thức

1. [UDataAsset — Epic API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UDataAsset?application_version=5.5): lớp nền và header tạo asset dữ liệu native.
2. [Data Assets — tài liệu Epic hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-assets-in-unreal-engine): phân biệt Data Asset, Primary Data Asset và khả năng Asset Manager. Trang không ghim phiên bản hiện hiển thị UE 5.9; không coi nó là chứng nhận bộ mã đã build trên 5.9.
3. [Structs — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/structs-in-unreal-engine?application_version=5.6): USTRUCT, GENERATED_BODY và property reflected.
4. [Properties — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): quyền edit/read, metadata số và ranh giới Editor.
5. [Data Validation — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6): điểm mở rộng IsDataValid/validator khi cần tích hợp Editor; bài chưa triển khai adapter đó.
6. [Object Pointers — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): tham chiếu UObject và ý nghĩa property giữ mạnh.
7. [Write C++ Tests — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): cấu trúc Simple Automation Test và phạm vi macro.
