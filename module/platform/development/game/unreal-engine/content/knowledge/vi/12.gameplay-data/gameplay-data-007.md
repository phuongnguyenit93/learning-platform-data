# Phân biệt định nghĩa asset bất biến với trạng thái thay đổi trong lượt chơi

> **Trọng tâm bài học:** Hai quầy có thể dùng chung một định nghĩa asset nhưng tiến độ của từng khách phải thuộc đúng model và đúng lượt. **Nguyên tắc cốt lõi:** Giữ một bản copy giá trị của luật đã được chấp nhận, phân biệt stamp định nghĩa với identity lượt và chỉ đổi chúng qua cổng có kiểm tra; Data Asset, BlueprintReadOnly hay const riêng lẻ không khóa mọi đường sửa nội dung.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại trường thuộc định nghĩa thiết kế, cấu hình instance, bản chụp luật hay tiến độ của một lượt.
2. Giải thích vì sao Data Asset, property chỉ đọc từ Blueprint và hàm C++ `const` không tạo ra cùng một mức bảo đảm bất biến.
3. Tạo một lượt dùng bản sao giá trị không có tham chiếu UObject, không đọc lại asset để quyết định luật giữa lượt.
4. Phát hiện hai payload khác nhau dùng cùng định danh và phiên bản trong phạm vi bộ điều phối của ca mẫu.
5. Ngăn vé của quầy khác hoặc lượt cũ sửa tiến độ của lượt hiện hành.
6. Lập chứng cứ riêng cho model, asset, hai instance trong map và nội dung phân phối, không biến kết quả kỳ vọng thành báo cáo đã chạy.

## 1. Bất biến là hợp đồng có phạm vi

Bài thuộc chương **Dữ liệu gameplay**, module Unreal Engine với Blueprint và C++. Ngữ cảnh là bảo tàng ảo: khách xác nhận đã xem các phần của khu trưng bày. Ví dụ không có mua bán, phần thưởng giá trị thật hoặc tài khoản.

“Asset bất biến” cần được cụ thể hóa: ai không được sửa, trong khoảng nào, trường nào được giữ ổn định và chuyện gì xảy ra khi có bản mới? Designer vẫn cần sửa nội dung trong Editor; gameplay lại không nên dùng định nghĩa chung làm nơi cất count của từng khách.

Mẫu chọn chính sách **snapshot tại lúc nhận cấu hình**. Asset chứa luật biên soạn; model native của từng quầy giữ bản copy giá trị và tiến độ riêng. Khi Running, model không đọc lại nguồn. Bài không khóa bộ nhớ hoặc package, không cung cấp hot reload, network, SaveGame hay background task.

Epic mô tả Data Asset là instance chứa dữ liệu cho một hệ thống. Kế thừa UDataAsset không tự biến dữ liệu thành hằng toàn cục. [UDataAsset, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UDataAsset?application_version=5.5)

| Cơ chế | Điều nó thể hiện | Không thay thế cho |
| --- | --- | --- |
| BlueprintReadOnly | Blueprint đọc nhưng không gán property qua đường công bố ấy | Quyền sửa của C++ hoặc Editor |
| Hàm C++ const | Đường gọi không sửa member thông thường qua this | Bất biến của mọi alias và đích con trỏ |
| Private member | Thu hẹp nơi truy cập C++ trực tiếp | Chính sách dùng asset của toàn dự án |
| Snapshot giá trị | Lượt quyết định bằng dữ liệu đã chụp | Clone sâu một UObject được trỏ tới |
| Property nguồn mạnh | Lifetime của tham chiếu nguồn trong fixture | Khóa nội dung hoặc lưu xuống đĩa |

Đừng clone mọi asset cho mỗi lượt chỉ vì sợ chia sẻ. Ca này chỉ cần copy tối đa tám tên và vài số nguyên; mesh/texture lớn cần thiết kế khác. Ngược lại, đừng cất AcceptedIds trong asset chỉ vì asset đã có sẵn: hai quầy dùng cùng instance có thể nhìn cùng state.

## 2. Bốn lớp dữ liệu và ba loại identity

Phòng thử GalleryEditionLab có quầy A/B gán chung DA_Weave_V1; mỗi quầy có một model native không copy được.

| Lớp | Dữ liệu | Chủ ghi | Thời hạn |
| --- | --- | --- | --- |
| Định nghĩa | DefinitionId, Edition, RequiredIds, UnknownLimit | Designer | Một bản nội dung |
| Cấu hình quầy | AssignedSource | Người lắp map | Instance quầy |
| Luật có hiệu lực | EffectiveSpec | Model khi nhận cấu hình | Tới lần cấu hình mới được nhận |
| Tiến độ | RunId, Sequence, AcceptedIds, UnknownCount, Phase | Model qua lệnh | Một lượt |

DefinitionId trả lời “luật nào?”, Edition trả lời “bản nào?”. OwnerId phân biệt hai model, RunId/Sequence phân biệt lượt trên cùng model. Không dùng tên Actor, địa chỉ hay thứ tự Get All Actors làm ID bền. GUID của ca cũng không là khóa xác thực hoặc quyền bảo mật.

Edition không phải schema version. Đổi danh sách mục tiêu là thay nội dung; thêm loại trường mới là thay cấu trúc mà code đọc. Fixture chỉ xử lý Edition cho một schema cố định, không migrate save hoặc xác minh manifest phát hành.

EffectiveSpec chỉ chứa FName, số nguyên và mảng FName. Sửa candidate sau copy không đổi dữ liệu model đã nhận. Nếu thêm UObject reference, copy trường reference vẫn trỏ tới cùng đích; phải review từng member thay vì dùng tên “snapshot” để suy bất biến sâu.

Actor dùng property TObjectPtr để giữ nguồn và provenance. Đây là đường giữ lifetime, không phải luật khóa nội dung. Model không có tham chiếu tới asset và không cần dereference nó trong Mark. [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

## 3. Sản phẩm mẫu: định nghĩa và lượt riêng của GalleryEditionLab

### 3.1. Dữ kiện của ba asset

| Asset | DefinitionId | Edition | RequiredIds, đúng thứ tự | UnknownLimit |
| --- | --- | --- | --- | --- |
| DA_Weave_V1 | WEAVE | 1 | THREAD, DYE, LOOM | 2 |
| DA_Weave_Drift | WEAVE | 1 | THREAD, DYE, LOOM | 3 |
| DA_Weave_V2 | WEAVE | 2 | THREAD, LOOM | 1 |

Drift là đầu vào hợp lệ về miền nhưng cố ý dùng cùng stamp với V1 cho payload khác. Chỉ model đã nhận V1 mới có baseline để từ chối drift; model mới không thể suy ra toàn bộ nội dung dự án. Dùng asset Drift riêng, không sửa V1 trong PIE để tạo ca.

Miền hợp lệ: ID khác None; Edition 1–1.000; RequiredIds có 1–8 tên khác None và không trùng; UnknownLimit 1–5. Đây là giới hạn riêng của bài. Không clamp dữ liệu sai rồi giữ stamp cũ. Thứ tự RequiredIds là một phần payload để so drift, dù luật hoàn thành không bắt thứ tự xem.

### 3.2. Cấu hình và reset khác nhau

- Khi Running, không nhận cấu hình mới.
- Sau lần nhận đầu, model chỉ nhận cùng DefinitionId.
- Edition thấp hơn bị từ chối; cùng Edition/payload khác bị từ chối.
- Cùng stamp/payload trả true/NO_CHANGE, giữ cả snapshot terminal.
- Edition cao hơn được nhận khi không Running: model Ready, bỏ tiến độ/vé cũ, không reset Sequence.
- BeginRun với Edition kỳ vọng đúng mới tạo RunId, tăng Sequence và xóa count/lỗi.
- Fixture không lưu lịch sử trước một cấu hình mới.

### 3.3. Vé và kết quả lệnh

Mark cần ticket đúng OwnerId, RunId, Sequence. Mục tiêu mới được nhận tăng tập; mục tiêu trùng trả ALREADY_ACCEPTED không tiêu lỗi. None bị từ chối không tiêu lỗi. ID lạ khác None tăng UnknownCount rồi trả false; đạt limit thì Failed. False vì vậy không luôn có nghĩa state bất biến.

Đủ mục tiêu thì Completed. Completed/Failed không nhận thêm Mark. Close đúng vé chuyển Closed nhưng giữ count; Close lặp là NO_CHANGE. Chỉ BeginRun mở lượt mới. Sau EndPlay, Actor ngừng nhận/đọc gameplay dù dữ liệu có thể còn trong bộ nhớ.

### 3.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Đọc asset thành candidate"] --> B{"Miền và stamp kỳ vọng đúng"}
    B -->|Không| C["Trả lỗi không đổi model"]
    B -->|Có| D{"Không Running"}
    D -->|Không| C
    D -->|Có| E{"ID và Edition phù hợp baseline cục bộ"}
    E -->|Không| C
    E -->|Có| F["Copy luật và Ready hoặc NO_CHANGE"]
    F --> G["BeginRun với Edition kỳ vọng"]
    G --> H["Cấp ticket model và lượt"]
    H --> I["Mark kiểm tra ticket"]
    I --> J{"Đủ dấu hay hết ngân sách lỗi"}
    J -->|Chưa| I
    J -->|Có| K["Completed hoặc Failed"]
    K --> L["Close hoặc BeginRun mới"]
```

Actor kiểm tra context và đọc asset trước khi gọi model; lỗi ở tầng nguồn có thể xuất hiện trước lỗi Running. So thứ tự code khi lập oracle, không dùng sơ đồ thay cho mọi nhánh validation.

## 4. Chuẩn bị và giới hạn bằng chứng

Mốc thiết kế: dự án C++ thử riêng UE 5.6, module GalleryEditionLab, Standalone. API nền có nguồn 5.5 sẽ ghi rõ. **Chưa có build, UHT, Automation, PIE hoặc packaged run của bộ mã này.** Mọi oracle cần được kiểm chứng trong engine thực, không phải log đã thu.

Tất cả lệnh Actor đồng bộ trên game thread, không I/O hay callback tùy biến. Muốn thêm mạng, persistence hoặc hot reload cần hợp đồng khác. Giữ generated include cuối các include trong header reflected, đổi GALLERYEDITIONLAB_API theo module thực.

Tám tệp bài học:

```text
Public/GalleryEditionTypes.h
Public/GalleryEditionDefinition.h
Public/GalleryEditionModel.h
Public/GalleryEditionKiosk.h
Private/GalleryEditionDefinition.cpp
Private/GalleryEditionModel.cpp
Private/GalleryEditionKiosk.cpp
Private/Tests/GalleryEditionModelTest.cpp
```

Trong Build.cs đã có sẵn, bảo đảm dependency, không ghi đè toàn project:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

## 5. Định nghĩa và các kiểu dữ liệu

### 5.1. GalleryEditionTypes.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryEditionTypes.generated.h"

UENUM(BlueprintType)
enum class EGalleryEditionPhase : uint8
{
    Unconfigured,
    Ready,
    Running,
    Completed,
    Failed,
    Closed
};

USTRUCT(BlueprintType)
struct GALLERYEDITIONLAB_API FGalleryEditionSpec
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Definition")
    FName DefinitionId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Definition")
    int32 Edition = 0;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Definition")
    TArray<FName> RequiredIds;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Definition")
    int32 UnknownLimit = 0;
};

USTRUCT(BlueprintType)
struct GALLERYEDITIONLAB_API FGalleryEditionTicket
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    FGuid OwnerId;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    FGuid RunId;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    int32 Sequence = 0;
};

USTRUCT(BlueprintType)
struct GALLERYEDITIONLAB_API FGalleryEditionSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    EGalleryEditionPhase Phase =
        EGalleryEditionPhase::Unconfigured;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    FGuid OwnerId;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    FGuid RunId;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    int32 Sequence = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    FGalleryEditionSpec EffectiveSpec;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    TArray<FName> AcceptedIds;

    UPROPERTY(BlueprintReadOnly, Category = "Run")
    int32 UnknownCount = 0;
};

GALLERYEDITIONLAB_API bool ValidateGalleryEditionSpec(
    const FGalleryEditionSpec& Candidate,
    FString& OutError);

GALLERYEDITIONLAB_API bool SameGalleryEditionPayload(
    const FGalleryEditionSpec& A,
    const FGalleryEditionSpec& B);
```

Specifier trên struct phục vụ biên soạn hoặc đọc Blueprint theo từng trường. `BlueprintReadOnly` không biến các member C++ public thành bất biến toàn ứng dụng. Actor/model mới là ranh giới quyền ghi của fixture. [Properties, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

### 5.2. GalleryEditionDefinition.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GalleryEditionTypes.h"
#include "GalleryEditionDefinition.generated.h"

UCLASS(BlueprintType)
class GALLERYEDITIONLAB_API UGalleryEditionDefinition
    : public UDataAsset
{
    GENERATED_BODY()

public:
    bool TryCopySpec(
        FGalleryEditionSpec& OutSpec,
        FString& OutError) const;

private:
    UPROPERTY(EditAnywhere, Category = "Definition")
    FGalleryEditionSpec AuthoredSpec;
};
```

### 5.3. GalleryEditionDefinition.cpp

```cpp
#include "GalleryEditionDefinition.h"

bool ValidateGalleryEditionSpec(
    const FGalleryEditionSpec& Candidate,
    FString& OutError)
{
    OutError.Reset();

    if (Candidate.DefinitionId.IsNone())
    {
        OutError = TEXT("MISSING_DEFINITION_ID");
        return false;
    }

    if (Candidate.Edition < 1 || Candidate.Edition > 1000)
    {
        OutError = TEXT("EDITION_OUT_OF_RANGE");
        return false;
    }

    if (Candidate.RequiredIds.Num() < 1
        || Candidate.RequiredIds.Num() > 8)
    {
        OutError = TEXT("REQUIRED_COUNT_OUT_OF_RANGE");
        return false;
    }

    TSet<FName> Seen;
    for (const FName Id : Candidate.RequiredIds)
    {
        if (Id.IsNone())
        {
            OutError = TEXT("EMPTY_REQUIRED_ID");
            return false;
        }

        if (Seen.Contains(Id))
        {
            OutError = TEXT("DUPLICATE_REQUIRED_ID");
            return false;
        }

        Seen.Add(Id);
    }

    if (Candidate.UnknownLimit < 1
        || Candidate.UnknownLimit > 5)
    {
        OutError = TEXT("UNKNOWN_LIMIT_OUT_OF_RANGE");
        return false;
    }

    return true;
}

bool SameGalleryEditionPayload(
    const FGalleryEditionSpec& A,
    const FGalleryEditionSpec& B)
{
    return A.DefinitionId == B.DefinitionId
        && A.Edition == B.Edition
        && A.RequiredIds == B.RequiredIds
        && A.UnknownLimit == B.UnknownLimit;
}

bool UGalleryEditionDefinition::TryCopySpec(
    FGalleryEditionSpec& OutSpec,
    FString& OutError) const
{
    OutSpec = FGalleryEditionSpec();

    FGalleryEditionSpec Candidate = AuthoredSpec;
    if (!ValidateGalleryEditionSpec(Candidate, OutError))
    {
        return false;
    }

    OutSpec = MoveTemp(Candidate);
    return true;
}
```

OutSpec luôn mặc định khi validation thất bại. Không được đọc mảng trống đó rồi kết luận asset đã bị xóa: đây là output của lời gọi lỗi, không là quyền sửa nguồn.

Hàm so payload không dùng raw memory, pointer address hoặc hash không giải thích. Với schema nhỏ của bài, so các trường có nghĩa rõ và dễ kiểm chứng. Đổi schema phải đổi validator và phép so; nếu quên một trường mới, cơ chế drift sẽ không còn bảo vệ đầy đủ hợp đồng.

Mẫu không override `IsDataValid`. Vì vậy, một ảnh “Validate Assets passed” trong Editor chưa chứng minh chính hàm trên đã chạy. Muốn nối kiểm tra vào workflow nội dung, phải có adapter theo cơ chế Epic và ca kiểm chứng riêng. [Data Validation, Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6)

## 6. Model: quyền nhận phiên bản và tiến độ không chia sẻ

### 6.1. GalleryEditionModel.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryEditionTypes.h"

class GALLERYEDITIONLAB_API FGalleryEditionModel
{
public:
    FGalleryEditionModel();

    FGalleryEditionModel(const FGalleryEditionModel&) = delete;
    FGalleryEditionModel& operator=(
        const FGalleryEditionModel&) = delete;
    FGalleryEditionModel(FGalleryEditionModel&&) = delete;
    FGalleryEditionModel& operator=(
        FGalleryEditionModel&&) = delete;

    bool Configure(
        const FGalleryEditionSpec& Candidate,
        FName ExpectedDefinitionId,
        int32 ExpectedEdition,
        FString& OutError);

    bool BeginRun(
        int32 ExpectedEdition,
        FGalleryEditionTicket& OutTicket,
        FString& OutError);

    bool Mark(
        const FGalleryEditionTicket& Ticket,
        FName ObservedId,
        FString& OutError);

    bool Close(
        const FGalleryEditionTicket& Ticket,
        FString& OutError);

    void Shutdown();
    FGalleryEditionSnapshot Read() const;

private:
    bool CheckTicket(
        const FGalleryEditionTicket& Ticket,
        FString& OutError) const;

    FGuid OwnerId;
    FGuid CurrentRunId;
    int32 LastSequence = 0;
    bool bConfigured = false;
    bool bShutDown = false;

    FGalleryEditionSpec EffectiveSpec;
    EGalleryEditionPhase Phase =
        EGalleryEditionPhase::Unconfigured;
    TSet<FName> Accepted;
    int32 UnknownCount = 0;
};
```

### 6.2. GalleryEditionModel.cpp: cấu hình có điểm commit

```cpp
#include "GalleryEditionModel.h"

FGalleryEditionModel::FGalleryEditionModel()
    : OwnerId(FGuid::NewGuid())
{
}

bool FGalleryEditionModel::Configure(
    const FGalleryEditionSpec& Candidate,
    FName ExpectedDefinitionId,
    int32 ExpectedEdition,
    FString& OutError)
{
    OutError.Reset();

    if (bShutDown)
    {
        OutError = TEXT("SHUT_DOWN");
        return false;
    }

    if (!ValidateGalleryEditionSpec(Candidate, OutError))
    {
        return false;
    }

    if (Candidate.DefinitionId != ExpectedDefinitionId
        || Candidate.Edition != ExpectedEdition)
    {
        OutError = TEXT("UNEXPECTED_DEFINITION_STAMP");
        return false;
    }

    if (Phase == EGalleryEditionPhase::Running)
    {
        OutError = TEXT("RUNNING_LOCKS_DEFINITION");
        return false;
    }

    if (bConfigured)
    {
        if (Candidate.DefinitionId != EffectiveSpec.DefinitionId)
        {
            OutError = TEXT("DIFFERENT_DEFINITION_ID");
            return false;
        }

        if (Candidate.Edition < EffectiveSpec.Edition)
        {
            OutError = TEXT("EDITION_REGRESSION");
            return false;
        }

        if (Candidate.Edition == EffectiveSpec.Edition)
        {
            if (!SameGalleryEditionPayload(
                    Candidate, EffectiveSpec))
            {
                OutError = TEXT("DEFINITION_DRIFT");
                return false;
            }

            OutError = TEXT("NO_CHANGE");
            return true;
        }
    }

    // Commit only after every refusal above.
    EffectiveSpec = Candidate;
    bConfigured = true;
    Phase = EGalleryEditionPhase::Ready;
    CurrentRunId.Invalidate();
    Accepted.Reset();
    UnknownCount = 0;
    return true;
}

bool FGalleryEditionModel::BeginRun(
    int32 ExpectedEdition,
    FGalleryEditionTicket& OutTicket,
    FString& OutError)
{
    OutTicket = FGalleryEditionTicket();
    OutError.Reset();

    if (bShutDown)
    {
        OutError = TEXT("SHUT_DOWN");
        return false;
    }

    if (!bConfigured)
    {
        OutError = TEXT("NOT_CONFIGURED");
        return false;
    }

    if (ExpectedEdition != EffectiveSpec.Edition)
    {
        OutError = TEXT("UNEXPECTED_EDITION");
        return false;
    }

    if (Phase == EGalleryEditionPhase::Running)
    {
        OutError = TEXT("RUN_ALREADY_RUNNING");
        return false;
    }

    if (LastSequence == MAX_int32)
    {
        OutError = TEXT("SEQUENCE_EXHAUSTED");
        return false;
    }

    const FGuid NewRunId = FGuid::NewGuid();
    if (!OwnerId.IsValid() || !NewRunId.IsValid())
    {
        OutError = TEXT("INVALID_GENERATED_ID");
        return false;
    }

    CurrentRunId = NewRunId;
    ++LastSequence;
    Accepted.Reset();
    UnknownCount = 0;
    Phase = EGalleryEditionPhase::Running;

    OutTicket.OwnerId = OwnerId;
    OutTicket.RunId = CurrentRunId;
    OutTicket.Sequence = LastSequence;
    return true;
}
```

### 6.3. Kiểm tra vé, đánh dấu và đóng

```cpp
bool FGalleryEditionModel::CheckTicket(
    const FGalleryEditionTicket& Ticket,
    FString& OutError) const
{
    if (bShutDown)
    {
        OutError = TEXT("SHUT_DOWN");
        return false;
    }

    if (!bConfigured)
    {
        OutError = TEXT("NOT_CONFIGURED");
        return false;
    }

    if (!CurrentRunId.IsValid()
        || !Ticket.OwnerId.IsValid()
        || !Ticket.RunId.IsValid()
        || Ticket.OwnerId != OwnerId
        || Ticket.RunId != CurrentRunId
        || Ticket.Sequence != LastSequence)
    {
        OutError = TEXT("STALE_OR_FOREIGN_TICKET");
        return false;
    }

    return true;
}

bool FGalleryEditionModel::Mark(
    const FGalleryEditionTicket& Ticket,
    FName ObservedId,
    FString& OutError)
{
    OutError.Reset();
    if (!CheckTicket(Ticket, OutError))
    {
        return false;
    }

    if (Phase != EGalleryEditionPhase::Running)
    {
        OutError = TEXT("NOT_RUNNING");
        return false;
    }

    if (ObservedId.IsNone())
    {
        OutError = TEXT("EMPTY_OBSERVATION");
        return false;
    }

    if (!EffectiveSpec.RequiredIds.Contains(ObservedId))
    {
        ++UnknownCount;
        if (UnknownCount >= EffectiveSpec.UnknownLimit)
        {
            Phase = EGalleryEditionPhase::Failed;
        }

        OutError = TEXT("UNKNOWN_OBSERVATION_CONSUMED");
        return false;
    }

    if (Accepted.Contains(ObservedId))
    {
        OutError = TEXT("ALREADY_ACCEPTED");
        return false;
    }

    Accepted.Add(ObservedId);
    if (Accepted.Num() == EffectiveSpec.RequiredIds.Num())
    {
        Phase = EGalleryEditionPhase::Completed;
    }

    return true;
}

bool FGalleryEditionModel::Close(
    const FGalleryEditionTicket& Ticket,
    FString& OutError)
{
    OutError.Reset();
    if (!CheckTicket(Ticket, OutError))
    {
        return false;
    }

    if (Phase == EGalleryEditionPhase::Closed)
    {
        OutError = TEXT("NO_CHANGE");
        return true;
    }

    Phase = EGalleryEditionPhase::Closed;
    return true;
}

void FGalleryEditionModel::Shutdown()
{
    bShutDown = true;
    if (bConfigured)
    {
        Phase = EGalleryEditionPhase::Closed;
    }
}

FGalleryEditionSnapshot FGalleryEditionModel::Read() const
{
    FGalleryEditionSnapshot Result;
    Result.Phase = Phase;
    Result.OwnerId = OwnerId;
    Result.RunId = CurrentRunId;
    Result.Sequence = LastSequence;
    Result.EffectiveSpec = EffectiveSpec;
    Result.UnknownCount = UnknownCount;

    // Stable report order follows definition, not TSet iteration.
    for (const FName Id : EffectiveSpec.RequiredIds)
    {
        if (Accepted.Contains(Id))
        {
            Result.AcceptedIds.Add(Id);
        }
    }

    return Result;
}
```

Read trả bản sao có thứ tự ổn định theo RequiredIds. Hai snapshot có cùng mảng Accepted không chứng minh chúng thuộc cùng khách hoặc cùng lượt; vẫn phải so OwnerId và RunId.

## 7. Actor adapter: giữ tham chiếu nguồn mà không giữ luật sống

### 7.1. GalleryEditionKiosk.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryEditionTypes.h"
#include "GalleryEditionModel.h"
#include "GalleryEditionKiosk.generated.h"

class UGalleryEditionDefinition;

UCLASS()
class GALLERYEDITIONLAB_API AGalleryEditionKiosk : public AActor
{
    GENERATED_BODY()

public:
    AGalleryEditionKiosk();

    UFUNCTION(BlueprintCallable, Category = "Edition Lab")
    bool ConfigureAssigned(
        FName ExpectedDefinitionId,
        int32 ExpectedEdition,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Edition Lab")
    bool ConfigureFrom(
        UGalleryEditionDefinition* CandidateSource,
        FName ExpectedDefinitionId,
        int32 ExpectedEdition,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Edition Lab")
    bool BeginRun(
        int32 ExpectedEdition,
        FGalleryEditionTicket& OutTicket,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Edition Lab")
    bool Mark(
        const FGalleryEditionTicket& Ticket,
        FName ObservedId,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Edition Lab")
    bool CloseRun(
        const FGalleryEditionTicket& Ticket,
        FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Edition Lab")
    bool ReadSnapshot(
        FGalleryEditionSnapshot& OutSnapshot,
        FString& OutSourcePath) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CheckContext(FString& OutError) const;

    UPROPERTY(EditInstanceOnly, Category = "Edition Lab")
    TObjectPtr<UGalleryEditionDefinition> AssignedSource;

    UPROPERTY(Transient)
    TObjectPtr<UGalleryEditionDefinition> AcceptedSource;

    FGalleryEditionModel Model;
    bool bAvailable = false;
};
```

Hai tham chiếu có vai trò khác nhau. AssignedSource là cấu hình ban đầu của quầy trong map. AcceptedSource là provenance của **lần cấu hình model được nhận gần nhất có thay đổi**. Mẫu không có getter đưa con trỏ mutable nguồn cho UI; snapshot chỉ cho path chẩn đoán và các giá trị.

Giữ AcceptedSource không cần thiết để model tính count, vì model đã có copy. Nó phục vụ chứng cứ “đã đọc từ asset nào?” và chủ động tạo thêm một hard reference trong lúc Actor còn phục vụ. Đừng viết báo cáo rằng việc copy đã giải phóng asset khỏi bộ nhớ: Actor vẫn đang giữ các property nguồn, và có thể còn nhiều chủ giữ khác.

### 7.2. GalleryEditionKiosk.cpp

```cpp
#include "GalleryEditionKiosk.h"
#include "GalleryEditionDefinition.h"
#include "Engine/World.h"

AGalleryEditionKiosk::AGalleryEditionKiosk()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryEditionKiosk::BeginPlay()
{
    Super::BeginPlay();

    bAvailable = IsInGameThread()
        && !IsTemplate()
        && GetWorld() != nullptr
        && GetWorld()->GetNetMode() == NM_Standalone;
}

bool AGalleryEditionKiosk::CheckContext(
    FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread()
        || !bAvailable
        || IsTemplate()
        || GetWorld() == nullptr
        || GetWorld()->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("CONTEXT_UNAVAILABLE");
        return false;
    }

    return true;
}

bool AGalleryEditionKiosk::ConfigureAssigned(
    FName ExpectedDefinitionId,
    int32 ExpectedEdition,
    FString& OutError)
{
    return ConfigureFrom(
        AssignedSource.Get(),
        ExpectedDefinitionId,
        ExpectedEdition,
        OutError);
}

bool AGalleryEditionKiosk::ConfigureFrom(
    UGalleryEditionDefinition* CandidateSource,
    FName ExpectedDefinitionId,
    int32 ExpectedEdition,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (!IsValid(CandidateSource))
    {
        OutError = TEXT("SOURCE_UNAVAILABLE");
        return false;
    }

    FGalleryEditionSpec Candidate;
    const UGalleryEditionDefinition* ReadOnlySource =
        CandidateSource;

    if (!ReadOnlySource->TryCopySpec(Candidate, OutError))
    {
        return false;
    }

    if (!Model.Configure(
            Candidate,
            ExpectedDefinitionId,
            ExpectedEdition,
            OutError))
    {
        return false;
    }

    if (OutError != TEXT("NO_CHANGE"))
    {
        AcceptedSource = CandidateSource;
    }

    return true;
}

bool AGalleryEditionKiosk::BeginRun(
    int32 ExpectedEdition,
    FGalleryEditionTicket& OutTicket,
    FString& OutError)
{
    OutTicket = FGalleryEditionTicket();
    if (!CheckContext(OutError))
    {
        return false;
    }

    return Model.BeginRun(
        ExpectedEdition, OutTicket, OutError);
}

bool AGalleryEditionKiosk::Mark(
    const FGalleryEditionTicket& Ticket,
    FName ObservedId,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    return Model.Mark(Ticket, ObservedId, OutError);
}

bool AGalleryEditionKiosk::CloseRun(
    const FGalleryEditionTicket& Ticket,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    return Model.Close(Ticket, OutError);
}

bool AGalleryEditionKiosk::ReadSnapshot(
    FGalleryEditionSnapshot& OutSnapshot,
    FString& OutSourcePath) const
{
    OutSnapshot = FGalleryEditionSnapshot();
    OutSourcePath.Reset();

    FString Error;
    if (!CheckContext(Error))
    {
        return false;
    }

    OutSnapshot = Model.Read();
    OutSourcePath = IsValid(AcceptedSource.Get())
        ? AcceptedSource->GetPathName()
        : TEXT("(no accepted source)");

    return true;
}

void AGalleryEditionKiosk::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAvailable = false;
    Model.Shutdown();
    AcceptedSource = nullptr;
    AssignedSource = nullptr;

    Super::EndPlay(EndPlayReason);
}
```

NO_CHANGE giữ AcceptedSource cũ. Hai asset khác path nhưng cùng payload/stamp không tự được nhận là provenance mới chỉ vì caller đưa con trỏ khác. Muốn theo dõi mọi lần source được đề xuất phải có một nhật ký riêng; không lạm dụng trường “nguồn đã nhận” làm lịch sử yêu cầu.

### 7.3. Ranh giới của lỗi và của đọc snapshot

ReadSnapshot trả true có nghĩa context Actor còn được phép đọc; snapshot lúc đó có thể là Unconfigured. Không diễn giải true thành “đã có luật hợp lệ”. Caller phải xem Phase, stamp và RunId theo câu hỏi đang kiểm tra.

Sau EndPlay, ReadSnapshot trả false với output mặc định. Mẫu không tạo một hàm để người thử cố gọi Actor đã Destroy qua địa chỉ cũ. Nếu muốn biết việc đóng đã chạy, quan sát log/bằng chứng từ coordinator còn sống hoặc kiểm thử model trực tiếp; không biến phép chẩn đoán thành stale dereference.

## 8. Model test: copy, identity và phiên bản

Test dùng đúng model mà Actor chứa, không mở map hoặc sửa asset. Nó chỉ nhận các kết luận native được thể hiện bởi assertion; chưa chứng minh asset, Blueprint hay packaged.

### 8.1. GalleryEditionModelTest.cpp

```cpp
#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "GalleryEditionModel.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryEditionIsolationTest,
    "GalleryEdition.DefinitionRunIsolation",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryEditionIsolationTest::RunTest(
    const FString& Parameters)
{
    FGalleryEditionSpec V1;
    V1.DefinitionId = TEXT("WEAVE");
    V1.Edition = 1;
    V1.RequiredIds = {
        FName(TEXT("THREAD")), FName(TEXT("DYE")),
        FName(TEXT("LOOM"))
    };
    V1.UnknownLimit = 2;

    FGalleryEditionModel A;
    FGalleryEditionModel B;
    FGalleryEditionSpec Input = V1;
    FString E;
    TestTrue(TEXT("Configure A"),
        A.Configure(Input, TEXT("WEAVE"), 1, E));
    TestTrue(TEXT("Configure B"),
        B.Configure(Input, TEXT("WEAVE"), 1, E));
    TestTrue(TEXT("Owners differ"),
        A.Read().OwnerId != B.Read().OwnerId);

    Input.RequiredIds.Reset();
    TestEqual(TEXT("A keeps value copy"),
        A.Read().EffectiveSpec.RequiredIds.Num(), 3);

    FGalleryEditionTicket TA, TB, TA2;
    TestTrue(TEXT("Begin A"), A.BeginRun(1, TA, E));
    TestTrue(TEXT("Begin B"), B.BeginRun(1, TB, E));
    TestFalse(TEXT("Foreign ticket"),
        B.Mark(TA, TEXT("THREAD"), E));
    TestEqual(TEXT("Foreign reason"), E,
        FString(TEXT("STALE_OR_FOREIGN_TICKET")));
    TestEqual(TEXT("B unchanged"),
        B.Read().AcceptedIds.Num(), 0);

    TestTrue(TEXT("Add THREAD"),
        A.Mark(TA, TEXT("THREAD"), E));
    TestFalse(TEXT("Duplicate"),
        A.Mark(TA, TEXT("THREAD"), E));
    TestEqual(TEXT("A count one"),
        A.Read().AcceptedIds.Num(), 1);
    TestEqual(TEXT("No unknown consumed"),
        A.Read().UnknownCount, 0);

    FGalleryEditionSpec Drift = V1;
    Drift.UnknownLimit = 3;
    TestTrue(TEXT("Close A"), A.Close(TA, E));
    const FGuid ClosedRun = A.Read().RunId;
    TestFalse(TEXT("Drift rejected"),
        A.Configure(Drift, TEXT("WEAVE"), 1, E));
    TestEqual(TEXT("Drift reason"), E,
        FString(TEXT("DEFINITION_DRIFT")));
    TestTrue(TEXT("Closed run retained"),
        A.Read().RunId == ClosedRun
        && A.Read().Phase == EGalleryEditionPhase::Closed
        && A.Read().AcceptedIds.Num() == 1);

    TestTrue(TEXT("Same config"),
        A.Configure(V1, TEXT("WEAVE"), 1, E));
    TestEqual(TEXT("No change reason"), E,
        FString(TEXT("NO_CHANGE")));
    TestEqual(TEXT("No hidden reset"),
        A.Read().AcceptedIds.Num(), 1);

    FGalleryEditionSpec V2 = V1;
    V2.Edition = 2;
    V2.RequiredIds = {
        FName(TEXT("THREAD")), FName(TEXT("LOOM"))
    };
    V2.UnknownLimit = 1;
    TestTrue(TEXT("Configure V2"),
        A.Configure(V2, TEXT("WEAVE"), 2, E));
    TestTrue(TEXT("Begin V2"), A.BeginRun(2, TA2, E));
    TestTrue(TEXT("New identity"),
        TA2.RunId != TA.RunId && TA2.Sequence == 2);
    TestFalse(TEXT("Stale ticket"),
        A.Mark(TA, TEXT("THREAD"), E));
    TestTrue(TEXT("V2 first"),
        A.Mark(TA2, TEXT("THREAD"), E));
    TestTrue(TEXT("V2 last"),
        A.Mark(TA2, TEXT("LOOM"), E));
    TestTrue(TEXT("V2 completed"),
        A.Read().Phase == EGalleryEditionPhase::Completed);
    TestFalse(TEXT("No regression"),
        A.Configure(V1, TEXT("WEAVE"), 1, E));
    TestEqual(TEXT("Regression reason"), E,
        FString(TEXT("EDITION_REGRESSION")));

    TestFalse(TEXT("B unknown one"),
        B.Mark(TB, TEXT("OTHER"), E));
    TestFalse(TEXT("B unknown two"),
        B.Mark(TB, TEXT("OTHER"), E));
    TestTrue(TEXT("B failed independently"),
        B.Read().Phase == EGalleryEditionPhase::Failed
        && B.Read().UnknownCount == 2
        && A.Read().Phase == EGalleryEditionPhase::Completed);
    B.Shutdown();
    TestFalse(TEXT("Shutdown refuses"),
        B.BeginRun(1, TB, E));
    return true;
}
#endif
```

TestTrue/TestFalse ghi assertion vào framework; return true cuối không xóa assertion lỗi. Epic hướng dẫn Simple Automation Test và vị trí Private/Tests. Mẫu mang EditorContext, không tự chứng minh headless/dedicated hoặc packaged. [Write C++ Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

### 8.2. Giới hạn của test hiện có

Test kiểm tra các nhánh được viết, không mọi miền đầu vào. Ca thứ tự Running, None, different ID, context Actor và provenance cần matrix riêng. Phép sửa Input.RequiredIds sau Configure kiểm tra bản copy trong model, không phải hành vi chỉnh một uasset trong PIE.

Không cần thêm setter cho state nội bộ để tạo ảnh PASS. Các giới hạn như exhaustion cần seam kiểm thử có phạm vi riêng; chưa có seam đó trong bài. Không gọi hàng tỷ lần để chạm MAX_int32.

## 9. Dựng asset, driver và đối chiếu hai quầy

### 9.1. Tích hợp theo thứ tự

Sau khi UHT/build đạt trong môi trường thật, tạo ba Data Asset thuộc class UGalleryEditionDefinition theo bảng mục 3.1 rồi lưu. Đặt hai native AGalleryEditionKiosk vào map L_GalleryEdition; gán cùng V1 vào AssignedSource. Không cần mesh/widget để kiểm tra state.

Driver thử có reference A/B khác nhau, cùng World; refs V1/Drift/V2; ticket TA/TB/TA2. Giữ TA riêng khi mở TA2, không ghi đè vé cũ rồi báo đã kiểm tra stale. Coordinator có thể đưa reference Actor đặt sẵn cho PlayerController thử; không lấy phần tử đầu hai lần từ một mảng không được kiểm tra identity.

Logger Dump(Label,Kiosk) chỉ gọi ReadSnapshot. False thì in unavailable; true thì in Phase, OwnerId, RunId, Sequence, stamp, RequiredIds/UnknownLimit, AcceptedIds/UnknownCount và source path. Không Configure/Begin trong logger. Capture bool/diagnostic trước lệnh kế tiếp vì OutError sẽ bị ghi lại.

### 9.2. Baseline S00–S12

| Mốc | Lệnh | Oracle A | Oracle B |
| --- | --- | --- | --- |
| S00 | Dump hai quầy mới | Unconfigured, seq0, không RunId | Tương tự, OwnerId khác A |
| S01 | A/B ConfigureAssigned WEAVE/1 | Ready V1, required3/limit2 | Ready V1, cùng source |
| S02 | A Begin1 lưu TA; B Begin1 lưu TB | Running seq1, count0 | Running seq1, count0 |
| S03 | A Mark TA THREAD | true, count1/unknown0 | Không đổi |
| S04 | A Mark TA THREAD lần nữa | false ALREADY_ACCEPTED, 1/0 | Không đổi |
| S05 | B Mark TA DYE | Không đổi | false STALE_OR_FOREIGN_TICKET, 0/0 |
| S06 | A ConfigureFrom V2 WEAVE/2 | false RUNNING_LOCKS_DEFINITION; còn V1 | Không đổi |
| S07 | A Close TA rồi Configure Drift WEAVE/1 | Closed 1/0; drift false, còn V1 | Running V1 |
| S08 | A Configure V1 WEAVE/1 | true NO_CHANGE; Closed 1/0 | Không đổi |
| S09 | A Configure V2 WEAVE/2 | Ready V2, seq1, count0, không RunId | Running V1 |
| S10 | A Begin2 lưu TA2; A Mark TA THREAD | TA2 seq2; TA bị từ chối; Running 0/0 | Không đổi |
| S11 | A Mark TA2 THREAD rồi LOOM | Completed V2, count2/unknown0 | Không đổi |
| S12 | B Mark TB OTHER hai lần | Giữ Completed V2 | Running 0/1 rồi Failed 0/2 |

S07 có hai lời gọi, phải in riêng: Close đổi phase, drift không đổi. S10 Begin thành công không làm TA cũ hợp lệ. Source path A đổi sang V2 ở S09; B vẫn V1. Không cần nhân bản uasset để có hai effective edition ở hai model.

Các GUID không có giá trị literal cố định; ghi giá trị thật và đối chiếu bằng quan hệ equality/inequality trong cùng phiên. Không so OwnerId ở phiên PIE hôm trước với phiên hôm sau để nhận một oracle.

### 9.3. Ca từ chối độc lập

| Case | Setup và thao tác | Kỳ vọng |
| --- | --- | --- |
| R01 | Quầy mới, Begin1 | NOT_CONFIGURED; output ticket mặc định |
| R02 | Asset có ID mục tiêu trùng, Configure | DUPLICATE_REQUIRED_ID; không nhận |
| R03 | Candidate V1, expected WEAVE/2 | UNEXPECTED_DEFINITION_STAMP |
| R04 | Ready V1, Begin2 | UNEXPECTED_EDITION; chưa cấp RunId |
| R05 | Running V1, Mark None | EMPTY_OBSERVATION; UnknownCount và AcceptedIds giữ nguyên |
| R06 | Completed V1, Mark đúng vé | NOT_RUNNING |
| R07 | Closed V1, Close đúng vé lần nữa | true NO_CHANGE |
| R08 | Completed V2, Configure V1 | EDITION_REGRESSION; giữ V2 |
| R09 | Đã nhận WEAVE, đưa ID khác với expected khớp candidate | DIFFERENT_DEFINITION_ID |
| R10 | Model mới, Configure Drift WEAVE/1 | Được nhận: chưa biết baseline V1 |
| R11 | Closed V1, cùng stamp nhưng đảo thứ tự RequiredIds | DEFINITION_DRIFT |
| R12 | Hai asset khác path nhưng spec V1 giống nhau | NO_CHANGE, giữ provenance đầu |
| R13 | Actor ngoài Standalone | CONTEXT_UNAVAILABLE, chưa thử luật model |
| R14 | Model riêng, Shutdown rồi Configure | SHUT_DOWN |
| R15 | Sửa mảng trong snapshot đã đọc | Snapshot tiếp theo của model không đổi |
| R16 | Sau Begin lần hai, dùng Owner đúng nhưng Run cũ | STALE_OR_FOREIGN_TICKET |

Mỗi hàng bắt đầu bằng fixture mới hoặc setup riêng đã ghi. Không cộng R05 vào baseline rồi so số unknown ở S12. Thử overflow cần seam khác; guard được review tĩnh, chưa phải assertion đã chạy.

## 10. Đánh đổi và ranh giới cần giữ

**Copy luật thay vì đọc nguồn liên tục:** lượt giữ hợp đồng ổn định; đánh đổi là không tự nhận hotfix giữa chừng. Nếu Mark đọc UnknownLimit trực tiếp từ asset, luật có thể đổi dù count không đổi. Muốn live tuning phải thiết kế cổng chuyển phiên bản, không gọi đọc lại mỗi Tick như cách chữa cache.

**Model riêng thay vì state trong asset:** giải quyết đúng quyền sở hữu tiến độ, không cần clone cả cây UObject. Nhưng model không tự sống qua map hoặc process; lifetime vẫn thuộc Actor trong fixture.

**Stamp cùng phép so payload:** phát hiện quên tăng Edition trong phạm vi model đã thấy baseline. Nó không ký nội dung, không kiểm tra manifest toàn dự án và không phát hiện drift xảy ra trước lần đọc đầu. Đổi schema phải đổi cả validator/phép so.

**Không copy model, cho copy snapshot:** model có identity và quyền nhận lệnh; snapshot là báo cáo giá trị. Mở copy assignment để làm checkpoint có thể tạo hai chủ cùng nhận một vé. Muốn restore cần record và quy tắc identity riêng.

**Const và private là lớp phòng vệ, không khóa package:** xác định đường gọi thực, nơi copy và nguồn ghi có quyền. Không lấy việc widget thiếu node Set làm chứng minh bất biến toàn bộ cây tham chiếu.

### 10.1. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm gồm tám tệp ở mục 4–8, dependency của module, ba asset đã lưu, map L_GalleryEdition với hai quầy native khác instance, driver/logger ở mục 9 và hồ sơ S00–S12 cùng các ca R độc lập. Source không tạo sẵn asset hoặc binary của người học. Baseline nhận WEAVE/1 ở A/B; A nhận THREAD rồi đóng để đổi sang WEAVE/2, trong khi B vẫn chạy WEAVE/1. Cuối S12, A phải Completed/V2/seq2/count2/unknown0 với nguồn V2; B Failed/V1/seq1/count0/unknown2 với nguồn V1. Đó là oracle của chuỗi, không phải log đã thu. Giữ TA, TB và TA2 riêng cùng GUID thực; ghi cả bool, diagnostic, stamp và provenance tại từng mốc thay vì chỉ chụp hai count cuối.

Năm lựa chọn ở trên bảo vệ các phần khác nhau của hợp đồng. Copy giá trị chặn việc đọc luật live nhưng không bỏ hard reference nguồn mà Actor đang giữ. Model riêng ngăn dùng chung tiến độ nhưng tên lớp không chứng minh đã tạo hai instance. Stamp/payload phát hiện drift theo baseline cục bộ chứ không là danh mục toàn dự án; không copy model giữ identity nhưng không bổ sung persistence. Const/private thu hẹp đường ghi của fixture nhưng không khóa package hoặc mọi alias. Thêm một trường tham chiếu, hotfix giữa lượt hay restore từ record phải mở lại đúng các ranh giới ấy, không chỉ đổi cách widget hiển thị.

**Thứ tự từ chối là một phần của ca:** Configure của model xét schema và stamp kỳ vọng trước Running, rồi mới xét ID/edition so với baseline đã nhận. Actor còn kiểm tra context và TryCopySpec trước khi gọi model. Vì vậy muốn nhận S06 là RUNNING_LOCKS_DEFINITION phải dùng V2 hợp lệ và expected WEAVE/2; một nguồn thiếu hoặc candidate lỗi miền là ca khác. Khi chưa qua setup, dừng ở diagnostic thực, không đổi oracle theo tầng lỗi khác để báo baseline đạt.

**False, true và đóng lượt không thay thế snapshot:** Mark OTHER hợp lệ về ticket làm tăng UnknownCount dù trả false; lần thứ hai của B làm Failed. Ngược lại, DEFINITION_DRIFT và EDITION_REGRESSION bị chặn trước commit, giữ luật và tiến độ đang có. NO_CHANGE trả true nhưng không reset Closed, RunId, Sequence hoặc AcceptedSource; CloseRun đổi phase mà giữ count, còn BeginRun được nhận mới cấp vé và xóa tiến độ. Chưa có bằng chứng runtime cho các nhánh ấy. Nếu cần đổi DefinitionId sau lần nhận đầu, fixture hiện từ chối; nó chưa có API unconfigure để caller tự coi BeginRun là xóa baseline.

## 11. Persistence là bài toán riêng

Asset còn ở bộ nhớ, model giữ luật đúng và dữ liệu đã ghi bền là ba câu hỏi khác nhau. Fixture không gọi save; snapshot Blueprint không là save file. Property nguồn mạnh giữ lifetime chứ không giữ dữ liệu qua restart.

Epic có hệ SaveGame riêng cho dữ liệu cần tồn tại giữa các phiên. Nếu mở rộng, record cần schema, stamp và tiến độ theo ID cùng chính sách khi edition cũ không còn được phân phối. Không lưu Actor reference của World cũ làm tiến độ. [Saving and Loading Your Game, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6)

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả thực tế | Cách sửa cụ thể |
| --- | --- | --- |
| A đánh dấu thì B tăng count | Tiến độ nằm trong asset hoặc hai biến cùng trỏ một quầy, nên tưởng hai khách mà chỉ có một chủ ghi | Ghi Actor/OwnerId của A/B; mỗi quầy chứa model riêng, asset chỉ giữ định nghĩa |
| Thay source rồi luật A đổi giữa lượt | Mark đọc nguồn live nên giới hạn có thể đổi dù tiến độ không đổi | Mark chỉ đọc EffectiveSpec đã nhận; thay edition qua Configure khi không Running |
| V1 bị đổi budget mà không ai báo | Chỉ so stamp bỏ qua payload khác, nên cùng tên phiên bản che hai bộ luật | So mọi trường có nghĩa của cùng edition; thêm trường thì cập nhật validator và phép so |
| Model mới nhận Drift bị báo là GC lỗi | Model chưa có baseline V1 nên không thể biết payload nào từng được phát hành | Đối chiếu R10; chỉ nhận guard cục bộ, cần pipeline riêng nếu kiểm tra catalog toàn dự án |
| Begin lại vẫn gửi TA | Caller giữ vé lượt cũ nên bị từ chối dù Edition không đổi | Giữ TA/TA2 riêng và dùng output ticket mới, không ghép OwnerId hiện hành với RunId cũ |
| Mở copy model để tạo B | Copy identity làm hai chủ có thể nhận cùng một vé, phá ý nghĩa instance | Dựng model mới; chỉ copy snapshot giá trị để trình bày |
| Cùng payload khác path làm mất provenance | Ghi nguồn trước kết quả commit/NO_CHANGE, báo đã nhận một nguồn chưa thực sự thay luật | Chỉ cập nhật AcceptedSource khi cấu hình thay đổi được nhận; log đề xuất cần trường riêng |
| ID lạ false nhưng số lỗi tăng bị gọi là rollback hỏng | Caller mặc định false nghĩa không side effect, bỏ qua nhánh tiêu lỗi đã đặc tả | Đọc UNKNOWN_OBSERVATION_CONSUMED cùng UnknownCount/Phase; không tự trừ lỗi để khớp giả định |
| UI refresh làm tiến độ tăng | Getter/logger phát lệnh nên số lần vẽ quyết định tiến độ | Chỉ ReadSnapshot trong refresh; Mark qua event thao tác có ticket hiện hành |
| Thêm texture vào spec rồi nhận bất biến sâu | Copy reference vẫn dùng chung đích nên alias ngoài model có thể sửa dữ liệu quan sát | Rà từng member, quyền ghi và lifetime; không mở rộng kết luận của schema chỉ chứa giá trị |
| Validate Assets xanh nhưng TryCopySpec vẫn từ chối | Chưa nối validator của bài vào hook Editor, nên hai cổng không đo cùng quy tắc | Nhận bool/error của TryCopySpec riêng; chỉ công bố tích hợp Editor sau khi có adapter và ca thử |
| Sau EndPlay vẫn dùng cached Actor | Lẫn việc vùng nhớ còn tồn tại với quyền gameplay, làm phép chẩn đoán gọi đối tượng đã hết vòng đời | Ngừng gọi endpoint cũ; thu dấu vết từ coordinator còn sống hoặc model test riêng |
| ExpectedEdition luôn chép từ candidate | Kỳ vọng mất độc lập nên nguồn nhầm vẫn tự khớp stamp của chính nó | Driver ghi stamp kỳ vọng của case trước khi đọc candidate; giữ diagnostic khi chúng lệch |
| Tăng Edition chỉ để reset count | Trộn thay nội dung với retry, làm provenance báo có bản luật mới không tồn tại | BeginRun mới cho lượt mới; chỉ tăng Edition khi định nghĩa thực sự thay đổi |

Không sửa bằng cách AddToRoot, ép GC, clone toàn asset hoặc làm field BlueprintReadWrite để logger “dễ dùng”. Các thay đổi đó không giải quyết cùng một nguyên nhân.

## 13. Bài thực hành độc lập

### Bài 1. Phân loại dữ liệu

Một trò xếp nhãn tranh có SetId, Edition, danh sách ID hợp lệ, SelectedFrame, AcceptedIds, MusicVolume và CurrentRunId. Chọn nơi giữ từng trường; giải thích vì sao MusicVolume chưa đủ dữ kiện để quyết định theo asset hay người dùng.

### Bài 2. Cùng luật, khác lượt

A/B cùng nhận WEAVE/1. A mở seq1, nhận THREAD; B mở seq1, nhận DYE. A đóng rồi mở seq2. Hãy cho count A/B, quan hệ OwnerId/RunId và kết quả khi A dùng TA cũ báo LOOM. Không bịa literal GUID.

### Bài 3. False có đổi state không?

Ba ca Running V1 riêng đều bắt đầu count1/unknown0: Mark None; Mark THREAD đã nhận; Mark OTHER. Cho diagnostic và unknown/phase sau mỗi ca. Sau đó chỉ trong ca OTHER, báo OTHER thêm lần nữa.

### Bài 4. Tính phiên bản

Model đã Closed V1 với count1. Lần lượt thử: cùng spec V1; V1 có UnknownLimit3; V2 đúng bảng; V1 đúng bảng. Ghi được nhận hay từ chối, phase, edition và count. Chuỗi này cùng một model, không phải bốn fixture độc lập.

### Bài 5. Review một refactor

Đề xuất đổi EffectiveSpec thành con trỏ asset, trả reference mutable AcceptedIds cho widget và cho model copy constructor mặc định để “save nhanh”. Nêu ít nhất ba hợp đồng bị phá và một phương án giữ nhu cầu hiển thị/checkpoint mà không nhận đã hỗ trợ persistence.

### Bài 6. Phân loại bằng chứng

Báo cáo: “Native test qua; hai Actor cùng class; có BlueprintReadOnly; vậy mọi asset bất biến, mọi lượt riêng và save qua restart an toàn”. Nêu bốn kết luận vượt bằng chứng và cách thu chứng cứ đúng cho hai instance trong map.

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai con trỏ asset khác tên chưa chứng minh hai tiến độ độc lập?
2. Const trên TryCopySpec bảo vệ gì và không bảo vệ gì?
3. Copy struct chứa TObjectPtr có tự tạo UObject mới không?
4. Edition khác Sequence ở đâu?
5. Tại sao cấu hình NO_CHANGE không reset lượt?
6. Model mới nhận Drift có mâu thuẫn với hợp đồng không?
7. UnknownCount tăng sau Mark false ở nhánh nào?
8. Snapshot Ready có Sequence1 và RunId invalid có hợp lệ không?
9. True của ReadSnapshot có nghĩa đã cấu hình không?
10. Test EditorContext có chứng minh packaged hoặc persistence không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** SetId/Edition/danh sách hợp lệ là định nghĩa; AcceptedIds/CurrentRunId là runtime lượt; SelectedFrame thuộc state của nơi chọn hoặc UI theo yêu cầu. MusicVolume có thể là default thiết kế hoặc lựa chọn người dùng: phải hỏi ý nghĩa và lifetime, không suy từ tên biến. Một trường có default từ asset vẫn có thể được copy sang preference riêng trước khi đổi.

**Bài 2.** Trước mở lại A/B đều count1. Sau A seq2, A count0, B count1; OwnerId A/B khác, RunId A2 khác A1. TA cũ bị STALE_OR_FOREIGN_TICKET, A vẫn count0. Cùng Sequence1 giữa hai quầy không tạo cùng lượt vì còn OwnerId/RunId.

**Bài 3.** None: EMPTY_OBSERVATION, unknown0/Running. THREAD trùng: ALREADY_ACCEPTED, unknown0/Running. OTHER: UNKNOWN_OBSERVATION_CONSUMED, unknown1/Running. OTHER lần nữa trong ca ấy cho unknown2/Failed; không đổi count1. Không cộng unknown giữa ba fixture.

**Bài 4.** V1 giống: true NO_CHANGE, Closed/V1/count1. V1 budget3: false DEFINITION_DRIFT, giữ trước. V2: true, Ready/V2/count0, RunId invalid nhưng Sequence không reset. V1 cuối: false EDITION_REGRESSION, giữ Ready V2/count0. Chưa có BeginRun V2 trong chuỗi.

**Bài 5.** Con trỏ live làm luật đổi theo nguồn; reference mutable cho UI bỏ cổng lệnh; copy model nhân identity/ticket. Giữ copy spec, getter snapshot giá trị; checkpoint cần record có schema/stamp và restore tạo identity có chủ đích. Chưa có save thực thì chỉ báo thiết kế record, không hứa restart.

**Bài 6.** Test native chưa thử asset/Actor integration; cùng class chưa khác instance; BlueprintReadOnly chưa bất biến sâu; chưa có save/restart. Trong map phải ghi identity A/B khác, cùng source path, ticket riêng và snapshot trước/sau S03–S12. Cổng persistence cần thiết kế và lần chạy khác.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Có thể vẫn trỏ cùng instance hoặc cùng model; kiểm tra identity và đường ghi state.
2. Nó thể hiện đường đọc C++ không sửa member thông thường qua this; không khóa mọi alias/package.
3. Không. Trường reference vẫn tham chiếu đích cũ; cần review riêng nếu có mutable subobject.
4. Edition là bản luật; Sequence là lượt trên một model, không reset vì nhận bản mới.
5. Vì không có cấu hình mới được commit; retry đã có BeginRun rõ ràng.
6. Không: guard chỉ biết baseline model đã nhận, không biết toàn bộ catalog.
7. ID lạ khác None, đúng ticket và đang Running; unknown có thể làm Failed.
8. Có, sau nhận V2 từ một model đã từng chạy seq1; chưa cấp lượt V2.
9. Không; context đọc có thể hợp lệ khi Phase Unconfigured.
10. Không; cần target/runner/output, save thật và chứng cứ đúng môi trường.

</details>

## 16. Checklist nghiệm thu và hồ sơ chưa chạy

- [ ] Chỉ ra nơi giữ định nghĩa, effective copy và state riêng.
- [ ] Ghi đúng ba asset và stamp/payload của từng nguồn.
- [ ] Giữ private source không có API ghi tiến độ.
- [ ] Xác nhận EffectiveSpec không chứa UObject reference.
- [ ] Đối chiếu đủ trường khi thêm schema vào phép so drift.
- [ ] A/B là hai instance và OwnerId khác nhau.
- [ ] Dùng TA/TA2 riêng cho phép thử vé cũ.
- [ ] Ghi bool cùng diagnostic và snapshot sau mỗi lệnh.
- [ ] Không dùng NO_CHANGE làm reset.
- [ ] Không coi unknown false là mọi state bất biến.
- [ ] Giữ model test riêng với ca asset/map.
- [ ] Dừng gọi Actor khi EndPlay.
- [ ] Không nhận persistence, mạng hoặc hot reload chưa có thiết kế.
- [ ] Lưu engine patch/build và lỗi đầu tiên của mỗi cổng.

| Cổng | Chứng cứ phải giữ | Hiện có |
| --- | --- | --- |
| Tích hợp | UHT/compiler của tám tệp, module/macro và binary đúng | NOT RUN |
| Model | Tên test, từng assertion, candidate copy và ticket | NOT RUN |
| Asset | Ba path/payload đã lưu, TryCopySpec đúng nguồn | NOT RUN |
| Hai instance | S00–S12 với identity, stamp, count và diagnostics | NOT RUN |
| Từ chối | R01–R16 ở đúng fixture và thứ tự, không gộp case | NOT RUN |
| Phân phối | Output mới có asset và đúng hành vi đã ghi | NOT RUN |

Nếu build lỗi, giữ runtime NOT RUN. Nếu A/B thực ra cùng Actor, chưa có phép thử isolation dù count đúng. Một snapshot cuối count2 không thay các bước từ chối hoặc provenance. Chỉ nhận PASS cho cổng đã có quan sát; không chép oracle vào observed.

### 16.1. Phân loại chứng cứ trước khi nhận kết quả

Ghi engine patch/build, target/configuration, NetMode, map, runtime class và identity A/B của đúng phiên bên cạnh sáu cổng. Các ô NOT RUN ở đây chưa phải kết quả thực thi. Build/UHT lỗi thì lưu lỗi đầu tiên và dừng trước các cổng runtime, không dùng binary cũ để nhận source mới. Tên test xuất hiện cũng chưa chứng minh từng assertion đã chạy.

Model test chỉ kiểm tra các đường trong RunTest: sửa Input sau copy không phải sửa uasset; test không tạo hai Actor, không kiểm tra AssignedSource hoặc ghi file save. Với S07/S10, giữ snapshot sau từng lời gọi trước khi phát lệnh tiếp; với R12, giữ cả hai path và AcceptedSource còn là nguồn đầu. Nếu không tạo được setup của R13 hoặc một nhánh giới hạn counter, ghi chưa thử thay vì giả diagnostic. Khi bước đầu lệch, lưu FAIL cùng dữ kiện thực và để các bước chưa thực hiện là chưa thử; không Configure/Begin lại rồi dùng ảnh cuối thay chuỗi ban đầu. Nội dung packaged và persistence vẫn cần cổng riêng, không suy từ state còn trong bộ nhớ.

## 17. Tài liệu tham khảo chính thức

1. [UDataAsset — Epic API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UDataAsset?application_version=5.5): class/header và asset instance, không là cơ chế hằng toàn cục.
2. [Properties — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): quyền biên soạn/Blueprint/serialization của property; tách chúng khỏi ownership.
3. [Object Pointers — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): tham chiếu UObject và vai trò giữ sống, không phải snapshot sâu.
4. [Data Validation — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-validation-in-unreal-engine?application_version=5.6): điểm tích hợp validator; bài chưa nối hook Editor.
5. [Write C++ Tests — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): Simple Automation Test và vị trí mã thử.
6. [Saving and Loading Your Game — Epic UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6): cơ chế persistence riêng khi cần mở rộng, chưa có trong fixture.

Các nguồn giải thích hợp đồng engine. GalleryEditionLab, ID/edition cụ thể, code model/adapter, các oracle và bài tập là thiết kế học tập của bài, chưa được thực thi trong Unreal. API 5.5 không là chứng nhận bộ mã đã build với engine 5.6; luôn đối chiếu header/project thực trước nghiệm thu.
