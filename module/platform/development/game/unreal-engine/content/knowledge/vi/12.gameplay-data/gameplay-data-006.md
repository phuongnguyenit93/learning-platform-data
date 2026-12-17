# Thiết kế mô hình vật phẩm, mục tiêu và điều kiện mở khóa từ dữ liệu

> **Trọng tâm bài học:** Một tấm thẻ thu được, một mục tiêu đã đạt và một phòng được mở là ba loại dữ kiện khác nhau. **Nguyên tắc cốt lõi:** Để dữ liệu mô tả quan hệ, một model duy nhất quyết định kết quả và giao diện chỉ đọc kết quả; không dùng tên hiển thị hoặc số lần callback làm nguồn sự thật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Tách định nghĩa vật phẩm, trạng thái số lượng, mục tiêu và quy tắc mở nội dung.
2. Kiểm tra ID trùng, tham chiếu thiếu, điều kiện bất khả thi và chu trình trước khi mở lượt.
3. Tính mục tiêu theo thứ tự phụ thuộc, kể cả khi mảng tác giả không viết đúng thứ tự đó.
4. Phân biệt thử lại cùng một biên nhận với một lần nhận vật phẩm mới.
5. Giải thích phạm vi của một lệnh bị từ chối, một lượt bị đóng và một lượt được tạo lại.
6. Thu bằng chứng riêng cho validator, model, Data Asset và tích hợp Actor.

Bài thuộc chương **Dữ liệu gameplay**, module Unreal Engine với Blueprint và C++. Ca học tập là sổ thẻ tham quan của bảo tàng ảo. Thẻ chỉ là dữ liệu trong một project thử, không có mua bán, phần thưởng giá trị thật, tài khoản hoặc dịch vụ bên ngoài.

**Mốc thiết kế:** Unreal Engine 5.6, module C++ ví dụ `GalleryUnlockLab`, Standalone một người, các lệnh đồng bộ trên game thread. Source và graph dưới đây **chưa được build hoặc chạy trong Unreal**. Các bảng là oracle cần kiểm chứng, không phải log đã thu.

## 1. Phân biệt bốn mô hình trước khi chọn container

| Loại | Trả lời câu hỏi | Ví dụ | Ai sửa trong fixture? |
|---|---|---|---|
| Định nghĩa vật phẩm | ID này có nghĩa gì, được giữ tối đa bao nhiêu? | ITEM_GLASS, cap 3 | Người biên soạn asset trước lượt |
| Số lượng runtime | Lượt hiện hành đang có bao nhiêu? | ITEM_GLASS = 2 | Model qua lệnh Grant |
| Mục tiêu | Điều kiện nào đã được thỏa mãn? | GOAL_GLASS cần 2 thẻ kính | Model suy ra từ dữ liệu |
| Nội dung được mở | Người dùng hiện đủ điều kiện xem phòng nào? | UNLOCK_STUDIO | Model suy ra từ các mục tiêu |

Định nghĩa không chứa Count, Completed hoặc Opened của một người. Hai Actor dùng cùng một Data Asset phải có hai bộ tiến độ khác nhau. Ngược lại, đổi tên hiển thị của “Thẻ kính” không được biến thành mất vật phẩm vì logic tìm theo chuỗi đã dịch.

Data Asset phù hợp cho bộ định nghĩa được người thiết kế gán trong Editor. Epic mô tả cách tạo asset từ lớp kế thừa `UDataAsset`; đây không tự là nơi lưu tiến độ phiên. [Data Assets — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-assets-in-unreal-engine?application_version=5.6)

Trong fixture, `FName` là khóa có kiểm soát như ITEM_GLASS, còn `FText` dành cho nhãn. Tài liệu Epic nêu so sánh FName không phân biệt hoa thường. Vì thế ITEM_GLASS và item_glass không là hai ID độc lập; quy tắc viết hoa là quy ước biên soạn, không phải cách tạo namespace mới. [FName — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fname-in-unreal-engine?application_version=5.6)

## 2. Sản phẩm mẫu: mô hình GalleryUnlockLab từ vật phẩm tới nội dung

### 2.1. Dữ kiện cố định

Catalog ID là CATALOG_MUSEUM_A, SchemaVersion = 1.

**Bốn vật phẩm:**

| ID | Nhãn gợi ý | MaxCount |
|---|---|---:|
| ITEM_GLASS | Thẻ kính | 3 |
| ITEM_SOUND | Thẻ âm thanh | 1 |
| ITEM_LABEL | Thẻ đọc nhãn | 1 |
| ITEM_PATTERN | Thẻ hoa văn | 1 |

**Bốn mục tiêu:** dữ liệu cố ý đặt GOAL_COMPARE trước GOAL_GLASS để kiểm tra thứ tự phụ thuộc.

| Vị trí mảng | Goal ID | Item ID | RequiredCount | PrerequisiteGoals |
|---:|---|---|---:|---|
| 0 | GOAL_COMPARE | ITEM_PATTERN | 1 | GOAL_GLASS |
| 1 | GOAL_GLASS | ITEM_GLASS | 2 | rỗng |
| 2 | GOAL_SOUND | ITEM_SOUND | 1 | rỗng |
| 3 | GOAL_LABEL | ITEM_LABEL | 1 | rỗng |

**Hai nội dung:**

| Unlock ID | AllGoals | AnyGoals |
|---|---|---|
| UNLOCK_BALCONY | GOAL_GLASS | rỗng |
| UNLOCK_STUDIO | GOAL_COMPARE | GOAL_SOUND, GOAL_LABEL |

Mục tiêu cần đủ count và mọi prerequisite. Không tiêu item; thẻ nhận trước vẫn được tính khi prerequisite đạt sau.

Một unlock đạt khi tất cả AllGoals đạt và, nếu AnyGoals không rỗng, ít nhất một goal trong AnyGoals đạt. AnyGoals rỗng nghĩa không thêm điều kiện OR. Cả hai mảng cùng rỗng bị validator từ chối, không tạo một nội dung “mở sẵn” ngoài ý muốn.

Ở đây unlock không cấp thêm item, goal không tự phát lệnh Grant và không có chuỗi thưởng. Đường suy luận chỉ là **số lượng → goal → unlock**, nên không tạo vòng phản hồi giữa mở phòng và sinh thẻ.

### 2.2. Chu trình và dữ liệu không hợp lệ

Validator kiểm tra trước khi tạo lượt:

- Catalog ID khác None, schema đúng 1.
- Có 1–16 item, 1–32 goal và 1–16 unlock.
- Mọi ID item/goal/unlock duy nhất, kể cả khác loại.
- Item cap trong 1–9; yêu cầu goal dương và không vượt cap item.
- Goal trỏ tới item thật; prerequisite trỏ tới goal thật, không lặp, không tự trỏ.
- Mỗi danh sách điều kiện dài tối đa 8.
- Hai danh sách All/Any của một unlock không lặp và không chồng cùng một goal.
- Đồ thị prerequisite không có chu trình.

Kiểm tra cap không phải một chứng minh game thật luôn phát đủ thẻ. Nó chỉ loại mục tiêu cần 4 thẻ trong khi định nghĩa chỉ cho giữ 3. Tính đủ nguồn cấp, level design và khả năng tiếp cận vẫn cần ca tích hợp riêng.

Không chuyển ngay mảng tác giả sang TMap rồi mới tìm ID trùng: Add một khóa trùng có thể thay giá trị trước. Fixture giữ TArray lúc nhập, kiểm tra uniqueness rồi mới dựng index. Epic mô tả TMap có khóa duy nhất, Find hỗ trợ nhánh không tìm thấy và thứ tự lặp không là thứ tự tác giả. [Map Containers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6)

### 2.3. Biên nhận, lượt và revision

Mỗi lần cấp có `ExpectedRunId`, `ReceiptId`, `ItemId`, `Amount`.

- Receipt mới và hợp lệ: thêm số lượng, tính lại kết quả, ghi receipt, tăng revision một.
- Cùng receipt, cùng item/amount: thành công kiểu AlreadyApplied, không tăng gì.
- Cùng receipt nhưng payload khác: RECEIPT_CONFLICT.
- Một receipt khác cho cùng item: là sự kiện mới, vẫn chịu cap.
- Lệnh vượt cap: không nhận một phần, không ghi receipt.
- Receipt chỉ có ý nghĩa trong một RunId. Run mới bắt đầu với ledger rỗng.
- Số receipt mỗi lượt giới hạn 128; giới hạn được xét sau nhánh retry giống hệt.

Đây là idempotence trong model bộ nhớ, không là bảo đảm exactly-once của network hoặc lưu trữ. Không lấy chuỗi tùy ý từ client rồi coi là bằng chứng người chơi đã nhặt vật phẩm. Driver đặt receipt cố định để kiểm tra hợp đồng; tuyến game thật phải tạo event identity từ nguồn được tin cậy.

Start chỉ được nhận khi chưa có lượt active. Catalog mới sai không xóa kết quả lượt cũ đã đóng. Close đúng lượt có thể gọi lặp: lần đầu active=false và revision tăng; lần sau true nhưng không đổi revision. EndPlay kết thúc quyền sử dụng Actor, khác với người dùng đóng lượt để mở lượt mới.

### 2.4. Luồng trách nhiệm

```mermaid
flowchart TD
    A["Asset định nghĩa"] --> B["Kiểm tra ID miền và tham chiếu"]
    B --> C{"Đồ thị không chu trình"}
    C -->|Không| D["Từ chối giữ trạng thái cũ"]
    C -->|Có| E["Copy chương trình đã kiểm tra"]
    E --> F["Mở RunId mới với số lượng 0"]
    F --> G["Grant mang run receipt item amount"]
    G --> H{"Context và run hiện hành"}
    H -->|Không| I["Không áp dụng"]
    H -->|Có| J{"Receipt cũ hay mới"}
    J -->|Giống| K["AlreadyApplied không đổi revision"]
    J -->|Xung đột| I
    J -->|Mới| L{"Không vượt cap và ngân sách"}
    L -->|Không| I
    L -->|Có| M["Tính goal theo thứ tự phụ thuộc"]
    M --> N["Tính All và Any cho unlock"]
    N --> O["Commit counts kết quả và receipt"]
    O --> P["Snapshot giá trị cho giao diện"]
    K --> P
    I --> P
```

Sơ đồ không chứa một callback tự phát vật phẩm mới sau unlock. Điều này giúp một lệnh có tập side effect hữu hạn và có thể đối chiếu bằng số.

## 3. Chuẩn bị project và artifact

Tạo project C++ thử riêng. Mẫu dùng macro `GALLERYUNLOCKLAB_API`; thay bằng macro của module thực tế, giữ tên file/lớp/generated header thống nhất. Thêm vào dependency hiện có, không xóa phần cấu hình project cần:

```csharp
PublicDependencyModuleNames.AddRange(new string[]
{
    "Core", "CoreUObject", "Engine"
});
```

Bảy tệp:

```text
Source/GalleryUnlockLab/
  Public/GalleryUnlockTypes.h
  Public/GalleryUnlockCatalog.h
  Public/GalleryUnlockModel.h
  Private/GalleryUnlockModel.cpp
  Public/GalleryUnlockHost.h
  Private/GalleryUnlockHost.cpp
  Private/Tests/GalleryUnlockModelTest.cpp
```

Model không có UObject pointer, World, timer, UI hoặc delegate. Các định nghĩa sao chép chỉ chứa giá trị và mảng giá trị; không giả rằng copy struct bất kỳ sẽ clone UObject mà nó trỏ tới. Catalog được Actor giữ qua property; model không giữ asset để đọc lại giữa lượt.

## 4. Kiểu dữ liệu và catalog

### 4.1. GalleryUnlockTypes.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryUnlockTypes.generated.h"

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryItemDef
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FText DisplayName;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, meta=(ClampMin="1", ClampMax="9"))
    int32 MaxCount = 1;
};

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryGoalDef
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FName ItemId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    int32 RequiredCount = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FName> PrerequisiteGoals;
};

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryUnlockDef
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FName Id = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FName> AllGoals;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FName> AnyGoals;
};

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryUnlockSpec
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    FName CatalogId = NAME_None;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    int32 SchemaVersion = 1;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FGalleryItemDef> Items;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FGalleryGoalDef> Goals;

    UPROPERTY(EditAnywhere, BlueprintReadOnly)
    TArray<FGalleryUnlockDef> Unlocks;
};

UENUM(BlueprintType)
enum class EGalleryGrantDisposition : uint8
{
    NotApplied,
    Applied,
    AlreadyApplied
};

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryItemBalance
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName ItemId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    int32 Count = 0;
};

USTRUCT(BlueprintType)
struct GALLERYUNLOCKLAB_API FGalleryUnlockSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName CatalogId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    int32 RunId = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 Revision = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bActive = false;

    UPROPERTY(BlueprintReadOnly)
    int32 ReceiptCount = 0;

    UPROPERTY(BlueprintReadOnly)
    TArray<FGalleryItemBalance> Balances;

    UPROPERTY(BlueprintReadOnly)
    TArray<FName> CompletedGoals;

    UPROPERTY(BlueprintReadOnly)
    TArray<FName> OpenContent;
};
```

ClampMin/ClampMax hỗ trợ biên soạn; model vẫn kiểm tra miền. BlueprintReadOnly giới hạn đường ghi từ Blueprint theo khai báo, không biến asset thành immutable ở mọi tuyến C++ hoặc công cụ. Tài liệu Properties mô tả specifier và metadata; quy tắc nghiệp vụ của bài nằm trong compiler bên dưới. [Properties — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-uproperties?application_version=5.6)

### 4.2. GalleryUnlockCatalog.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GalleryUnlockTypes.h"
#include "GalleryUnlockCatalog.generated.h"

UCLASS(BlueprintType)
class GALLERYUNLOCKLAB_API UGalleryUnlockCatalog : public UDataAsset
{
    GENERATED_BODY()

public:
    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category="Gallery")
    FGalleryUnlockSpec Definition;
};
```

Catalog không có Count của khách. Không đặt biến runtime vào Definition để tiện widget đọc. Cũng không khai báo một hàm tên Validate rồi cho rằng Editor tự gọi nó: fixture chưa nối `IsDataValid` hay `UEditorValidatorBase`. Epic cung cấp các điểm mở rộng đó cho validation tích hợp Editor; lời gọi Build của bài là một cổng runtime riêng. [Data Validation — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-validation-in-unreal-engine?application_version=5.6)

## 5. Compiler và model native

### 5.1. GalleryUnlockModel.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryUnlockTypes.h"

struct GALLERYUNLOCKLAB_API FGalleryCompiledUnlocks
{
    FGalleryUnlockSpec Spec;
    TMap<FName, int32> ItemIndex;
    TMap<FName, int32> GoalIndex;
    TArray<int32> GoalOrder;
};

class GALLERYUNLOCKLAB_API FGalleryUnlockCompiler
{
public:
    static bool Build(
        const FGalleryUnlockSpec& Source,
        FGalleryCompiledUnlocks& OutProgram,
        FString& OutError);
};

class GALLERYUNLOCKLAB_API FGalleryUnlockModel
{
public:
    bool StartNewRun(
        const FGalleryUnlockSpec& Source,
        int32& OutRunId,
        FString& OutError);

    bool Grant(
        int32 ExpectedRunId,
        FName ReceiptId,
        FName ItemId,
        int32 Amount,
        EGalleryGrantDisposition& OutDisposition,
        FString& OutError);

    bool CloseRun(int32 ExpectedRunId, FString& OutError);
    FGalleryUnlockSnapshot ReadSnapshot() const;

private:
    struct FReceipt
    {
        FName ItemId = NAME_None;
        int32 Amount = 0;
    };

    static void Evaluate(
        const FGalleryCompiledUnlocks& InProgram,
        const TArray<int32>& InCounts,
        TSet<FName>& OutGoals,
        TSet<FName>& OutUnlocks);

    FGalleryCompiledUnlocks Program;
    TArray<int32> Counts;
    TSet<FName> CompletedGoals;
    TSet<FName> OpenContent;
    TMap<FName, FReceipt> Receipts;
    int32 LastRunId = 0;
    int32 Revision = 0;
    bool bActive = false;
};
```

TSet biểu đạt membership, không phải lịch sử có thứ tự. Snapshot sẽ đi lại mảng định nghĩa để có thứ tự trình bày ổn định theo tác giả. Không đọc “phần tử đầu của TSet” để chọn phòng mặc định. [Set Containers — UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/set-containers-in-unreal-engine?application_version=5.6)

### 5.2. GalleryUnlockModel.cpp — kiểm tra và biên dịch

Ba phần 5.2, 5.3 và 5.4 nối vào **cùng một** file .cpp, không phải ba implementation trùng lớp.

```cpp
#include "GalleryUnlockModel.h"

bool FGalleryUnlockCompiler::Build(
    const FGalleryUnlockSpec& Source,
    FGalleryCompiledUnlocks& OutProgram,
    FString& OutError)
{
    OutProgram = FGalleryCompiledUnlocks{};
    OutError.Reset();

    auto Fail = [&OutError](const FString& Message)
    {
        OutError = Message;
        return false;
    };

    if (Source.CatalogId.IsNone() || Source.SchemaVersion != 1)
    {
        return Fail(TEXT("INVALID_CATALOG_OR_SCHEMA"));
    }

    if (Source.Items.Num() < 1 || Source.Items.Num() > 16
        || Source.Goals.Num() < 1 || Source.Goals.Num() > 32
        || Source.Unlocks.Num() < 1 || Source.Unlocks.Num() > 16)
    {
        return Fail(TEXT("DEFINITION_SIZE_OUT_OF_RANGE"));
    }

    FGalleryCompiledUnlocks Candidate;
    Candidate.Spec = Source;
    TSet<FName> AllIds;

    auto ReserveId = [&AllIds, &OutError](FName Id)
    {
        if (Id.IsNone() || AllIds.Contains(Id))
        {
            OutError = FString::Printf(
                TEXT("EMPTY_OR_DUPLICATE_ID:%s"), *Id.ToString());
            return false;
        }
        AllIds.Add(Id);
        return true;
    };

    for (int32 I = 0; I < Source.Items.Num(); ++I)
    {
        const FGalleryItemDef& Item = Source.Items[I];
        if (!ReserveId(Item.Id))
        {
            return false;
        }
        if (Item.MaxCount < 1 || Item.MaxCount > 9)
        {
            return Fail(TEXT("ITEM_CAP_OUT_OF_RANGE"));
        }
        Candidate.ItemIndex.Add(Item.Id, I);
    }

    for (int32 I = 0; I < Source.Goals.Num(); ++I)
    {
        const FGalleryGoalDef& Goal = Source.Goals[I];
        if (!ReserveId(Goal.Id))
        {
            return false;
        }
        Candidate.GoalIndex.Add(Goal.Id, I);
    }

    for (const FGalleryUnlockDef& Rule : Source.Unlocks)
    {
        if (!ReserveId(Rule.Id))
        {
            return false;
        }
    }

    for (const FGalleryGoalDef& Goal : Source.Goals)
    {
        const int32* ItemI = Candidate.ItemIndex.Find(Goal.ItemId);
        if (ItemI == nullptr)
        {
            return Fail(TEXT("GOAL_REFERENCES_UNKNOWN_ITEM"));
        }
        if (Goal.RequiredCount < 1
            || Goal.RequiredCount > Source.Items[*ItemI].MaxCount)
        {
            return Fail(TEXT("GOAL_COUNT_NOT_FEASIBLE"));
        }
        if (Goal.PrerequisiteGoals.Num() > 8)
        {
            return Fail(TEXT("TOO_MANY_PREREQUISITES"));
        }

        TSet<FName> Seen;
        for (FName Parent : Goal.PrerequisiteGoals)
        {
            if (Parent == Goal.Id
                || !Candidate.GoalIndex.Contains(Parent)
                || Seen.Contains(Parent))
            {
                return Fail(TEXT("INVALID_GOAL_PREREQUISITE"));
            }
            Seen.Add(Parent);
        }
    }

    TSet<int32> Resolved;
    while (Candidate.GoalOrder.Num() < Source.Goals.Num())
    {
        int32 Next = INDEX_NONE;
        for (int32 I = 0; I < Source.Goals.Num(); ++I)
        {
            if (Resolved.Contains(I))
            {
                continue;
            }

            bool bParentsResolved = true;
            for (FName Parent : Source.Goals[I].PrerequisiteGoals)
            {
                const int32 ParentI =
                    Candidate.GoalIndex.FindChecked(Parent);
                if (!Resolved.Contains(ParentI))
                {
                    bParentsResolved = false;
                    break;
                }
            }

            if (bParentsResolved)
            {
                Next = I;
                break;
            }
        }

        if (Next == INDEX_NONE)
        {
            return Fail(TEXT("GOAL_PREREQUISITE_CYCLE"));
        }

        Resolved.Add(Next);
        Candidate.GoalOrder.Add(Next);
    }

    for (const FGalleryUnlockDef& Rule : Source.Unlocks)
    {
        if ((Rule.AllGoals.IsEmpty() && Rule.AnyGoals.IsEmpty())
            || Rule.AllGoals.Num() > 8 || Rule.AnyGoals.Num() > 8)
        {
            return Fail(TEXT("INVALID_UNLOCK_CONDITION_SIZE"));
        }

        TSet<FName> SeenAll;
        for (FName GoalId : Rule.AllGoals)
        {
            if (!Candidate.GoalIndex.Contains(GoalId)
                || SeenAll.Contains(GoalId))
            {
                return Fail(TEXT("INVALID_UNLOCK_ALL_GOAL"));
            }
            SeenAll.Add(GoalId);
        }

        TSet<FName> SeenAny;
        for (FName GoalId : Rule.AnyGoals)
        {
            if (!Candidate.GoalIndex.Contains(GoalId)
                || SeenAny.Contains(GoalId)
                || SeenAll.Contains(GoalId))
            {
                return Fail(TEXT("INVALID_UNLOCK_ANY_GOAL"));
            }
            SeenAny.Add(GoalId);
        }
    }

    OutProgram = MoveTemp(Candidate);
    return true;
}
```

Không dùng đệ quy theo dữ liệu tùy ý. Với tối đa 32 goal, vòng chọn node có mọi cha đã resolved là hữu hạn; một lượt không chọn được node trong khi còn node chưa xếp là chu trình. Cạnh ngầm từ item tới goal không tham gia chu trình goal, vì item không tự sinh từ goal trong schema này.

Thứ tự được chọn ổn định theo vị trí mảng khi có nhiều node sẵn sàng; không phải ưu tiên hiển thị hay thời điểm người chơi phải nhặt. Với catalog mẫu, GOAL_GLASS được xếp trước GOAL_COMPARE dù Compare đứng ở đầu mảng.

Build reset OutProgram trước khi làm. Caller không được dùng OutProgram từ lần Build thất bại. Model StartNewRun lại dùng một biến Candidate local, nên thất bại ở compiler không xóa Program cũ của model. Hai thời hạn output này không được gộp thành một kết luận “mọi out parameter đều giữ nguyên”.

### 5.3. GalleryUnlockModel.cpp — suy ra kết quả và mở lượt

```cpp
void FGalleryUnlockModel::Evaluate(
    const FGalleryCompiledUnlocks& InProgram,
    const TArray<int32>& InCounts,
    TSet<FName>& OutGoals,
    TSet<FName>& OutUnlocks)
{
    OutGoals.Reset();
    OutUnlocks.Reset();

    for (int32 GoalI : InProgram.GoalOrder)
    {
        const FGalleryGoalDef& Goal = InProgram.Spec.Goals[GoalI];
        const int32 ItemI = InProgram.ItemIndex.FindChecked(Goal.ItemId);
        bool bMet = InCounts[ItemI] >= Goal.RequiredCount;

        for (FName Parent : Goal.PrerequisiteGoals)
        {
            bMet = bMet && OutGoals.Contains(Parent);
        }

        if (bMet)
        {
            OutGoals.Add(Goal.Id);
        }
    }

    for (const FGalleryUnlockDef& Rule : InProgram.Spec.Unlocks)
    {
        bool bAll = true;
        for (FName GoalId : Rule.AllGoals)
        {
            bAll = bAll && OutGoals.Contains(GoalId);
        }

        bool bAny = Rule.AnyGoals.IsEmpty();
        for (FName GoalId : Rule.AnyGoals)
        {
            bAny = bAny || OutGoals.Contains(GoalId);
        }

        if (bAll && bAny)
        {
            OutUnlocks.Add(Rule.Id);
        }
    }
}

bool FGalleryUnlockModel::StartNewRun(
    const FGalleryUnlockSpec& Source,
    int32& OutRunId,
    FString& OutError)
{
    OutRunId = 0;
    OutError.Reset();

    if (bActive)
    {
        OutError = TEXT("RUN_ALREADY_ACTIVE");
        return false;
    }
    if (LastRunId == MAX_int32)
    {
        OutError = TEXT("RUN_ID_EXHAUSTED");
        return false;
    }

    FGalleryCompiledUnlocks Candidate;
    if (!FGalleryUnlockCompiler::Build(Source, Candidate, OutError))
    {
        return false;
    }

    TArray<int32> EmptyCounts;
    EmptyCounts.Init(0, Candidate.Spec.Items.Num());
    TSet<FName> InitialGoals;
    TSet<FName> InitialUnlocks;
    Evaluate(Candidate, EmptyCounts, InitialGoals, InitialUnlocks);

    Program = MoveTemp(Candidate);
    Counts = MoveTemp(EmptyCounts);
    CompletedGoals = MoveTemp(InitialGoals);
    OpenContent = MoveTemp(InitialUnlocks);
    Receipts.Reset();
    Revision = 0;
    ++LastRunId;
    bActive = true;
    OutRunId = LastRunId;
    return true;
}
```

Số lượng ban đầu bằng không và RequiredCount luôn dương, nên catalog hợp lệ không có goal đạt sẵn trong schema hiện hành. Code vẫn gọi Evaluate thay vì tạo một quy tắc khởi tạo khác. Nếu sau này thêm mục tiêu không cần item, phải đổi schema/validator và oracle cùng lúc.

Evaluate đọc toàn bộ dữ liệu đã kiểm tra, không gọi handler UI. Khi Glass đạt, nó có thể làm Glass và Compare cùng đạt trong một Grant nếu Pattern đã có. Không cần lệnh “refresh goal” thứ hai, không trông chờ widget được mở để đẩy bước tiếp theo.

### 5.4. GalleryUnlockModel.cpp — Grant, Close và snapshot

```cpp
bool FGalleryUnlockModel::Grant(
    int32 ExpectedRunId,
    FName ReceiptId,
    FName ItemId,
    int32 Amount,
    EGalleryGrantDisposition& OutDisposition,
    FString& OutError)
{
    OutDisposition = EGalleryGrantDisposition::NotApplied;
    OutError.Reset();

    if (!bActive)
    {
        OutError = TEXT("NO_ACTIVE_RUN");
        return false;
    }
    if (ExpectedRunId != LastRunId)
    {
        OutError = TEXT("STALE_RUN");
        return false;
    }
    if (ReceiptId.IsNone() || Amount < 1 || Amount > 9)
    {
        OutError = TEXT("INVALID_GRANT_INPUT");
        return false;
    }

    const int32* ItemI = Program.ItemIndex.Find(ItemId);
    if (ItemI == nullptr)
    {
        OutError = TEXT("UNKNOWN_ITEM");
        return false;
    }

    if (const FReceipt* Existing = Receipts.Find(ReceiptId))
    {
        if (Existing->ItemId != ItemId || Existing->Amount != Amount)
        {
            OutError = TEXT("RECEIPT_CONFLICT");
            return false;
        }
        OutDisposition = EGalleryGrantDisposition::AlreadyApplied;
        return true;
    }

    if (Receipts.Num() >= 128 || Revision == MAX_int32)
    {
        OutError = TEXT("RUN_BUDGET_EXHAUSTED");
        return false;
    }

    const int32 Cap = Program.Spec.Items[*ItemI].MaxCount;
    if (Amount > Cap - Counts[*ItemI])
    {
        OutError = TEXT("ITEM_CAP_EXCEEDED");
        return false;
    }

    TArray<int32> CandidateCounts = Counts;
    CandidateCounts[*ItemI] += Amount;
    TSet<FName> CandidateGoals;
    TSet<FName> CandidateUnlocks;
    Evaluate(Program, CandidateCounts, CandidateGoals, CandidateUnlocks);

    FReceipt Receipt;
    Receipt.ItemId = ItemId;
    Receipt.Amount = Amount;

    Counts = MoveTemp(CandidateCounts);
    CompletedGoals = MoveTemp(CandidateGoals);
    OpenContent = MoveTemp(CandidateUnlocks);
    Receipts.Add(ReceiptId, Receipt);
    ++Revision;
    OutDisposition = EGalleryGrantDisposition::Applied;
    return true;
}

bool FGalleryUnlockModel::CloseRun(
    int32 ExpectedRunId,
    FString& OutError)
{
    OutError.Reset();
    if (LastRunId == 0)
    {
        OutError = TEXT("NO_RUN");
        return false;
    }
    if (ExpectedRunId != LastRunId)
    {
        OutError = TEXT("STALE_RUN");
        return false;
    }
    if (!bActive)
    {
        return true;
    }
    if (Revision == MAX_int32)
    {
        OutError = TEXT("REVISION_EXHAUSTED");
        return false;
    }

    bActive = false;
    ++Revision;
    return true;
}

FGalleryUnlockSnapshot FGalleryUnlockModel::ReadSnapshot() const
{
    FGalleryUnlockSnapshot S;
    S.CatalogId = Program.Spec.CatalogId;
    S.RunId = LastRunId;
    S.Revision = Revision;
    S.bActive = bActive;
    S.ReceiptCount = Receipts.Num();

    for (int32 I = 0; I < Program.Spec.Items.Num(); ++I)
    {
        FGalleryItemBalance B;
        B.ItemId = Program.Spec.Items[I].Id;
        B.Count = Counts[I];
        S.Balances.Add(B);
    }

    for (const FGalleryGoalDef& Goal : Program.Spec.Goals)
    {
        if (CompletedGoals.Contains(Goal.Id))
        {
            S.CompletedGoals.Add(Goal.Id);
        }
    }

    for (const FGalleryUnlockDef& Rule : Program.Spec.Unlocks)
    {
        if (OpenContent.Contains(Rule.Id))
        {
            S.OpenContent.Add(Rule.Id);
        }
    }
    return S;
}
```

Đọc đoạn này theo thứ tự:

1. Hết quyền của lượt thì dừng trước lookup receipt.
2. Item không tồn tại thì không tạo một hàng inventory ngầm.
3. Retry cùng payload được xét trước cap; một lần đã nhận tới cap vẫn được retry để biết AlreadyApplied.
4. Amount vượt phần còn lại bị từ chối toàn bộ, không clamp xuống cho “tiện”.
5. Candidate chứa trạng thái dự kiến; chỉ sau tính xong mới thay bộ hiện hành.
6. Receipt chỉ ghi sau khi lệnh mới được nhận; failed receipt có thể dùng lại cho một payload hợp lệ khác vì nó chưa chiếm khóa.
7. Snapshot không sửa state và không tính số lần gọi getter thành progress.

Hợp đồng “không thay đổi khi từ chối” ở Grant nói về model hiện hành, không hứa OutError hay OutDisposition giữ giá trị cũ. Chúng được reset và điền theo lần gọi mới. Mẫu cũng không cam kết phục hồi sau lỗi cấp phát fatal hoặc tiến trình bị kết thúc; Candidate không biến các thao tác C++ thành một giao dịch bền trên đĩa.

Vì inventory chỉ tăng trong một lượt, tất cả prerequisite và unlock đều là điều kiện dương, kết quả goal/unlock có tính đơn điệu. Nếu thêm tiêu thụ item hoặc điều kiện phủ định, việc tính lại có thể khóa một phòng từng mở. Khi đó phải chọn chính sách “đã mở thì giữ” hay “đủ điều kiện hiện tại”, không âm thầm dùng code cũ.

## 6. Actor adapter: quyền dùng theo World, không theo widget

### 6.1. GalleryUnlockHost.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryUnlockModel.h"
#include "GalleryUnlockHost.generated.h"

class UGalleryUnlockCatalog;

UCLASS()
class GALLERYUNLOCKLAB_API AGalleryUnlockHost : public AActor
{
    GENERATED_BODY()

public:
    AGalleryUnlockHost();

    UFUNCTION(BlueprintCallable, Category="Gallery")
    bool StartFromCatalog(int32& OutRunId, FString& OutError);

    UFUNCTION(BlueprintCallable, Category="Gallery")
    bool GrantItem(
        int32 ExpectedRunId,
        FName ReceiptId,
        FName ItemId,
        int32 Amount,
        EGalleryGrantDisposition& OutDisposition,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category="Gallery")
    bool CloseRun(int32 ExpectedRunId, FString& OutError);

    UFUNCTION(BlueprintPure, Category="Gallery")
    bool ReadSnapshot(FGalleryUnlockSnapshot& OutSnapshot) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

    UPROPERTY(EditInstanceOnly, Category="Gallery")
    TObjectPtr<UGalleryUnlockCatalog> ConfiguredCatalog = nullptr;

private:
    bool CheckContext(FString& OutError) const;

    FGalleryUnlockModel Model;
    bool bReady = false;
};
```

### 6.2. GalleryUnlockHost.cpp

```cpp
#include "GalleryUnlockHost.h"
#include "GalleryUnlockCatalog.h"
#include "Engine/World.h"

AGalleryUnlockHost::AGalleryUnlockHost()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryUnlockHost::BeginPlay()
{
    Super::BeginPlay();
    UWorld* World = GetWorld();
    bReady = IsInGameThread() && HasAuthority()
        && World != nullptr && World->GetNetMode() == NM_Standalone;
}

bool AGalleryUnlockHost::CheckContext(FString& OutError) const
{
    OutError.Reset();
    const UWorld* World = GetWorld();
    if (!IsInGameThread() || !bReady || !HasAuthority()
        || World == nullptr || World->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("HOST_CONTEXT_UNAVAILABLE");
        return false;
    }
    return true;
}

bool AGalleryUnlockHost::StartFromCatalog(
    int32& OutRunId,
    FString& OutError)
{
    OutRunId = 0;
    if (!CheckContext(OutError))
    {
        return false;
    }
    if (!IsValid(ConfiguredCatalog))
    {
        OutError = TEXT("CATALOG_MISSING");
        return false;
    }
    return Model.StartNewRun(
        ConfiguredCatalog->Definition, OutRunId, OutError);
}

bool AGalleryUnlockHost::GrantItem(
    int32 ExpectedRunId,
    FName ReceiptId,
    FName ItemId,
    int32 Amount,
    EGalleryGrantDisposition& OutDisposition,
    FString& OutError)
{
    OutDisposition = EGalleryGrantDisposition::NotApplied;
    if (!CheckContext(OutError))
    {
        return false;
    }
    return Model.Grant(
        ExpectedRunId, ReceiptId, ItemId, Amount,
        OutDisposition, OutError);
}

bool AGalleryUnlockHost::CloseRun(
    int32 ExpectedRunId,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }
    return Model.CloseRun(ExpectedRunId, OutError);
}

bool AGalleryUnlockHost::ReadSnapshot(
    FGalleryUnlockSnapshot& OutSnapshot) const
{
    OutSnapshot = FGalleryUnlockSnapshot{};
    FString Error;
    if (!CheckContext(Error))
    {
        return false;
    }
    OutSnapshot = Model.ReadSnapshot();
    return true;
}

void AGalleryUnlockHost::EndPlay(const EEndPlayReason::Type Reason)
{
    bReady = false;
    const FGalleryUnlockSnapshot Before = Model.ReadSnapshot();
    if (Before.RunId > 0)
    {
        FString Ignored;
        Model.CloseRun(Before.RunId, Ignored);
    }
    Super::EndPlay(Reason);
}
```

Actor không Tick, không broadcast và không gọi widget. Driver bắt buộc xét bool trước khi đọc OutSnapshot: output mặc định khi host không dùng được không phải một lượt run 0 đã khởi tạo thành công. ReadSnapshot=true với bActive=false lại là trạng thái lịch sử của model còn trong host hợp lệ, không phải lỗi.

EndPlay thu quyền trước, không tự gửi “thưởng” cho các phòng đã mở và không giữ Actor map cũ làm kho persistence. Caller chỉ gọi khi reference Actor hiện hành hợp lệ; không dùng raw pointer tới Actor đã kết thúc để thử xem getter có chống mọi stale pointer hay không.

Mẫu khóa Standalone bằng NetMode lẫn authority. Không đưa vào listen server rồi suy từ HasAuthority rằng mỗi người có inventory riêng. Thiết kế mạng cần nơi lưu theo người, tuyến gửi lệnh được xác thực và cách công bố snapshot phù hợp, đều ngoài fixture.

## 7. Kiểm thử model bằng chính bộ dữ liệu

### 7.1. GalleryUnlockModelTest.cpp

Test không cần Data Asset hay Actor để tạo định nghĩa; nó gọi cùng compiler/model mà Actor sử dụng. Điều đó không chứng minh asset được biên soạn đúng. Các kiểm tra tích hợp asset ở mục 9 là cổng khác.

Epic minh họa khai báo Simple Automation Test bằng macro và quy ước đặt tệp trong Private/Tests. Ca dưới đây dùng EditorContext, không tự là bằng chứng đã chạy headless hoặc trên một target packaged. [Write C++ Tests — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6)

```cpp
#include "GalleryUnlockModel.h"

#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"

namespace GalleryUnlockTest
{
    FName N(const TCHAR* S) { return FName(S); }

    FGalleryUnlockSpec MakeSpec()
    {
        FGalleryUnlockSpec S;
        S.CatalogId = N(TEXT("CATALOG_MUSEUM_A"));
        auto Item = [&S](const TCHAR* Id, int32 Cap)
        {
            FGalleryItemDef D;
            D.Id = N(Id);
            D.MaxCount = Cap;
            D.DisplayName = FText::FromString(Id);
            S.Items.Add(D);
        };
        Item(TEXT("ITEM_GLASS"), 3);
        Item(TEXT("ITEM_SOUND"), 1);
        Item(TEXT("ITEM_LABEL"), 1);
        Item(TEXT("ITEM_PATTERN"), 1);

        auto Goal = [&S](const TCHAR* Id, const TCHAR* ItemId,
            int32 Need, TArray<FName> Parents)
        {
            FGalleryGoalDef D;
            D.Id = N(Id);
            D.ItemId = N(ItemId);
            D.RequiredCount = Need;
            D.PrerequisiteGoals = MoveTemp(Parents);
            S.Goals.Add(D);
        };
        Goal(TEXT("GOAL_COMPARE"), TEXT("ITEM_PATTERN"), 1,
            { N(TEXT("GOAL_GLASS")) });
        Goal(TEXT("GOAL_GLASS"), TEXT("ITEM_GLASS"), 2, {});
        Goal(TEXT("GOAL_SOUND"), TEXT("ITEM_SOUND"), 1, {});
        Goal(TEXT("GOAL_LABEL"), TEXT("ITEM_LABEL"), 1, {});

        FGalleryUnlockDef Balcony;
        Balcony.Id = N(TEXT("UNLOCK_BALCONY"));
        Balcony.AllGoals = { N(TEXT("GOAL_GLASS")) };
        S.Unlocks.Add(Balcony);
        FGalleryUnlockDef Studio;
        Studio.Id = N(TEXT("UNLOCK_STUDIO"));
        Studio.AllGoals = { N(TEXT("GOAL_COMPARE")) };
        Studio.AnyGoals = {
            N(TEXT("GOAL_SOUND")), N(TEXT("GOAL_LABEL")) };
        S.Unlocks.Add(Studio);
        return S;
    }

    int32 CountOf(const FGalleryUnlockSnapshot& S, FName Id)
    {
        for (const FGalleryItemBalance& B : S.Balances)
        {
            if (B.ItemId == Id) { return B.Count; }
        }
        return INDEX_NONE;
    }
}

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryUnlockModelTest, "GalleryUnlock.Rules.ItemsGoalsAndUnlocks",
    EAutomationTestFlags::EditorContext | EAutomationTestFlags::EngineFilter)

bool FGalleryUnlockModelTest::RunTest(const FString& Parameters)
{
    using namespace GalleryUnlockTest;
    FGalleryUnlockSpec Spec = MakeSpec();
    FGalleryCompiledUnlocks Compiled;
    FString Error;
    if (!FGalleryUnlockCompiler::Build(Spec, Compiled, Error))
    {
        AddError(FString(TEXT("Fixture rejected: ")) + Error);
        return false;
    }
    if (Compiled.GoalOrder.Num() != 4)
    {
        AddError(TEXT("Unexpected order size"));
        return false;
    }
    TestEqual(TEXT("Glass first"), Compiled.GoalOrder[0], 1);
    TestEqual(TEXT("Compare second"), Compiled.GoalOrder[1], 0);

    FGalleryUnlockModel A, B;
    int32 RunA = 0, RunB = 0, Rejected = 0;
    if (!A.StartNewRun(Spec, RunA, Error)
        || !B.StartNewRun(Spec, RunB, Error))
    {
        AddError(TEXT("Start fixture failed"));
        return false;
    }
    EGalleryGrantDisposition D;
    auto Give = [&A, &RunA, &D, &Error](
        const TCHAR* Receipt, const TCHAR* Item, int32 Amount)
    {
        return A.Grant(RunA, N(Receipt), N(Item), Amount, D, Error);
    };

    TestTrue(TEXT("Pattern"), Give(TEXT("P01"), TEXT("ITEM_PATTERN"), 1));
    TestEqual(TEXT("No goals yet"), A.ReadSnapshot().CompletedGoals.Num(), 0);
    TestTrue(TEXT("Glass one"), Give(TEXT("G01"), TEXT("ITEM_GLASS"), 1));
    TestTrue(TEXT("Retry"), Give(TEXT("G01"), TEXT("ITEM_GLASS"), 1));
    TestTrue(TEXT("Already"), D == EGalleryGrantDisposition::AlreadyApplied);
    TestEqual(TEXT("No retry revision"), A.ReadSnapshot().Revision, 2);
    TestFalse(TEXT("Conflict"), Give(TEXT("G01"), TEXT("ITEM_GLASS"), 2));
    TestEqual(TEXT("Conflict error"), Error, FString(TEXT("RECEIPT_CONFLICT")));
    TestFalse(TEXT("Unknown"), Give(TEXT("X01"), TEXT("ITEM_UNKNOWN"), 1));
    TestEqual(TEXT("No new row"), A.ReadSnapshot().Balances.Num(), 4);
    TestEqual(TEXT("No failure receipt"), A.ReadSnapshot().ReceiptCount, 2);

    TestTrue(TEXT("Glass two"), Give(TEXT("G02"), TEXT("ITEM_GLASS"), 1));
    auto S = A.ReadSnapshot();
    TestEqual(TEXT("Glass count"), CountOf(S, N(TEXT("ITEM_GLASS"))), 2);
    TestTrue(TEXT("Compare done"), S.CompletedGoals.Contains(N(TEXT("GOAL_COMPARE"))));
    TestTrue(TEXT("Balcony"), S.OpenContent.Contains(N(TEXT("UNLOCK_BALCONY"))));
    TestFalse(TEXT("No studio"), S.OpenContent.Contains(N(TEXT("UNLOCK_STUDIO"))));
    TestTrue(TEXT("Label"), Give(TEXT("L01"), TEXT("ITEM_LABEL"), 1));
    TestTrue(TEXT("Studio"), A.ReadSnapshot().OpenContent.Contains(N(TEXT("UNLOCK_STUDIO"))));
    TestFalse(TEXT("Cap"), Give(TEXT("L02"), TEXT("ITEM_LABEL"), 1));
    TestEqual(TEXT("Cap error"), Error, FString(TEXT("ITEM_CAP_EXCEEDED")));
    TestEqual(TEXT("Ledger four"), A.ReadSnapshot().ReceiptCount, 4);
    TestTrue(TEXT("Sound"), Give(TEXT("S01"), TEXT("ITEM_SOUND"), 1));
    TestEqual(TEXT("All goals"), A.ReadSnapshot().CompletedGoals.Num(), 4);
    TestEqual(TEXT("Revision five"), A.ReadSnapshot().Revision, 5);
    TestEqual(TEXT("B independent"), CountOf(B.ReadSnapshot(), N(TEXT("ITEM_GLASS"))), 0);

    TestFalse(TEXT("Active replace"), A.StartNewRun(Spec, Rejected, Error));
    TestEqual(TEXT("Rejected output"), Rejected, 0);
    TestTrue(TEXT("Close"), A.CloseRun(RunA, Error));
    TestTrue(TEXT("Close again"), A.CloseRun(RunA, Error));
    TestEqual(TEXT("One close revision"), A.ReadSnapshot().Revision, 6);
    TestFalse(TEXT("Closed grant"), Give(TEXT("G03"), TEXT("ITEM_GLASS"), 1));

    FGalleryUnlockSpec Bad = Spec;
    Bad.Goals[1].PrerequisiteGoals.Add(N(TEXT("GOAL_COMPARE")));
    TestFalse(TEXT("Cycle"), A.StartNewRun(Bad, Rejected, Error));
    TestEqual(TEXT("Cycle error"), Error, FString(TEXT("GOAL_PREREQUISITE_CYCLE")));
    TestEqual(TEXT("Old run"), A.ReadSnapshot().RunId, 1);
    TestEqual(TEXT("Old revision"), A.ReadSnapshot().Revision, 6);
    TestTrue(TEXT("New run"), A.StartNewRun(Spec, RunA, Error));
    TestEqual(TEXT("Run two"), RunA, 2);
    TestEqual(TEXT("New ledger"), A.ReadSnapshot().ReceiptCount, 0);
    TestFalse(TEXT("Stale"), A.Grant(
        1, N(TEXT("P01")), N(TEXT("ITEM_PATTERN")), 1, D, Error));
    TestEqual(TEXT("Stale error"), Error, FString(TEXT("STALE_RUN")));

    Bad = Spec;
    FGalleryItemDef Duplicate = Bad.Items[0];
    Bad.Items.Add(Duplicate);
    TestFalse(TEXT("Duplicate"),
        FGalleryUnlockCompiler::Build(Bad, Compiled, Error));
    TestTrue(TEXT("Output cleared"), Compiled.Spec.Items.IsEmpty());
    Bad = Spec;
    Bad.Goals[1].RequiredCount = 4;
    TestFalse(TEXT("Impossible"),
        FGalleryUnlockCompiler::Build(Bad, Compiled, Error));
    Bad = Spec;
    Bad.Unlocks[0].AllGoals.Reset();
    TestFalse(TEXT("Empty condition"),
        FGalleryUnlockCompiler::Build(Bad, Compiled, Error));
    return true;
}
#endif
```

Biến Rejected chỉ nhận output của Start bị từ chối; ticket RunB của model B không bị ghi đè. Caller thật chỉ cập nhật ticket đang dùng sau Start thành công.

Các TestTrue/TestEqual ghi nhận vào Automation Framework. Không lấy riêng return true cuối hàm làm bằng chứng mọi assertion đã đạt. Test trên chưa bao phủ mọi trường validator, không kiểm thử Actor/World, không biên dịch recipe Blueprint và không chứng minh tệp asset trên đĩa có đúng cấu hình.

## 8. Biên soạn asset và driver

Tạo Data Asset lớp GalleryUnlockCatalog tên DA_MuseumUnlocks, nhập bảng mục 2, giữ Compare đứng trước Glass rồi lưu. Tạo BP_UnlockHost; đặt hai instance A/B trong L_MuseumUnlocks, cùng gán asset đó. Không thêm Count runtime vào asset.

Controller debug nhận hai reference instance qua đăng ký từ Level Blueprint. Chỉ bật driver sau khi xác nhận A/B hợp lệ, khác nhau, cùng World. Không chọn Actor đầu tiên bằng tìm kiếm global để thay việc gán đúng chủ.

- StartA/B: gọi StartFromCatalog; chỉ lưu OutRunId thành TicketA/B khi true.
- GrantA: truyền TicketA cùng receipt/item/amount, ghi bool/disposition/error.
- DumpA/B: ReadSnapshot; chỉ Break output khi true, in counts và tên goal/unlock.
- CloseA: CloseRun(TicketA), ghi kết quả rồi Dump.
- Không có tuyến khác tự Grant khi UI mở hoặc tự Start mỗi lần refresh.

Widget tùy chọn chỉ thay danh sách hiển thị bằng snapshot hiện hành, không tự cộng Count theo disposition. Baseline phải dùng được khi không tạo widget. Driver là công cụ thử Standalone, không phải tuyến cấp vật phẩm được xác thực cho client mạng.

## 9. Ma trận nghiệm thu

### 9.1. Baseline A, B độc lập

A/B mở lượt riêng; chỉ cấp A. S0–S9 thuộc cùng một lượt.

| Mốc | Lệnh trên A | Rev | Glass/Sound/Label/Pattern | Goal/Open/Receipt |
|---|---|---:|---|---|
| S0 | Start | 0 | 0/0/0/0 | 0/0/0 |
| S1 | P01, Pattern1 | 1 | 0/0/0/1 | 0/0/1 |
| S2 | G01, Glass1 | 2 | 1/0/0/1 | 0/0/2 |
| S3 | retry G01, Glass1 | 2 | 1/0/0/1 | 0/0/2 |
| S4 | G01, Glass2: conflict | 2 | 1/0/0/1 | 0/0/2 |
| S5 | G02, Glass1 | 3 | 2/0/0/1 | 2/1/3 |
| S6 | L01, Label1 | 4 | 2/0/1/1 | 3/2/4 |
| S7 | L02, Label1: vượt cap | 4 | 2/0/1/1 | 3/2/4 |
| S8 | S01, Sound1 | 5 | 2/1/1/1 | 4/2/5 |
| S9 | Close hai lần | 6 | 2/1/1/1 | 4/2/5 |

S3 là true/AlreadyApplied; S4/S7 false/NotApplied. S5 đạt Glass và Compare nhưng thiếu nhánh Any cho Studio. S6 mở Studio nhờ Label; S8 vẫn là thay đổi mới dù số unlock không tăng.

Sau S9, host hợp lệ đọc được lịch sử với active=false. Start valid tiếp theo cấp run2/rev0/count0; lệnh run1 bị STALE_RUN khi run2 active. B vẫn run1/rev0/count0 dù cùng catalog.

### 9.2. Ca độc lập và bằng chứng

Dùng bản sao catalog hoặc fixture mới cho từng ca, không sửa baseline giữa lượt.

| Ca | Đầu vào | Kỳ vọng |
|---|---|---|
| V01 | ID trùng, kể cả khác hoa thường | Build từ chối |
| V02 | Goal tham chiếu item lạ | Không tạo lượt |
| V03 | Glass cần4, cap3 | GOAL_COUNT_NOT_FEASIBLE |
| V04 | Glass↔Compare | GOAL_PREREQUISITE_CYCLE |
| V05 | Unlock tham chiếu unlock như goal | Từ chối sai loại |
| V06 | Cùng goal ở All và Any | Từ chối chồng điều kiện |
| V07 | All/Any cùng rỗng | Không mở mặc định |
| V08 | Actor thiếu catalog | CATALOG_MISSING |
| V09 | Start khi active | Không reset |
| V10 | None/unknown/amount0 | Không thêm hàng hay receipt |
| V11 | Grant sau Close | NO_ACTIVE_RUN |
| V12 | Host EndPlay | Ngừng dùng nguồn cũ |
| V13 | Ngoài Standalone | Context từ chối |

Mọi ca hiện **NOT RUN**. Khi thử, giữ engine patch/build, target/configuration, map, identity A/B, asset thật, input, kết quả và snapshot trước/sau. Build/UHT lỗi thì dừng runtime; model test không thay chứng cứ asset/Actor/World. V12 không cần gọi raw pointer cũ để kích lỗi.

### 9.3. Cổng chứng cứ của đúng catalog và lượt chạy

Gắn hồ sơ với bảy tệp source, DA_MuseumUnlocks đã lưu, hai host A/B và driver mục 8. Ghi engine patch/build, target/configuration, NetMode, map, asset path và identity A/B. Bảng này **chưa chạy**, không là log đã quan sát.

| Cổng | Bằng chứng phải giữ trong môi trường thực | Hiện có |
| --- | --- | --- |
| Tích hợp | UHT/compiler của đủ bảy tệp, đúng module/macro và binary tương ứng source | NOT RUN |
| Catalog | Bốn item, bốn goal, hai unlock; Compare đứng trước Glass; V01–V07 dùng bản sao riêng | NOT RUN |
| Model | Test được đăng ký và kết quả từng assertion của chính compiler/model | NOT RUN |
| Hai chủ runtime | S0–S8 ghi counts/goal/unlock/revision của A; B chưa đổi dù cùng asset | NOT RUN |
| Retry và từ chối | Bool/disposition/error S3/S4/S7 và snapshot; lệnh lỗi không ghi receipt | NOT RUN |
| Đóng và lượt mới | Close lặp, Start tiếp theo và lệnh ticket cũ; không gọi host hết vòng đời | NOT RUN |
| Phân phối | Output packaged mới chứa catalog đúng; persistence/mạng vẫn là yêu cầu khác | NOT RUN |

Build lỗi thì dừng runtime và lưu lỗi đầu tiên. Model test tạo spec native nên không xác nhận asset đã lưu; PIE không chứng minh cook hoặc restart. Guard hết counter chưa có harness thì ghi chưa thử, không gọi hàng tỷ lệnh để tạo bằng chứng.

Khi baseline lệch, giữ diagnostic/snapshot ở bước đầu lệch trước khi Start lại hoặc cấp bù. Ảnh cuối đủ hai phòng không sửa được retry từng tăng sai revision. Một true cũng cần disposition: AlreadyApplied xác nhận ledger cũ, không là lần cấp mới.

## 10. Lựa chọn và đánh đổi

1. Copy định nghĩa: lượt không đổi ngầm theo asset, nhưng chưa có hot reload/migration.
2. Đồ thị goal hữu hạn: dễ phát hiện vòng, nhưng chưa có tiêu item, điều kiện thời gian hoặc thưởng tự động.
3. Receipt theo lượt: chống retry trùng, không xác thực nguồn vật lý của hai receipt khác nhau.
4. Tính lại từ counts: không phụ thuộc UI, chưa có benchmark cho catalog lớn.
5. Snapshot giá trị: không trao quyền ghi; dữ liệu sao chép vẫn có thể là lịch sử.
6. Không broadcast giữa commit: giữ hợp đồng đồng bộ; thêm callback tái nhập phải thiết kế lại.

Persistence, networking và quyền cấp item không được coi là đã giải quyết bởi sáu lựa chọn này.

### 10.1. Bàn giao ca đầu-cuối và nhánh ngoại lệ

Ca mục 9.1 nối đủ sản phẩm: bảy tệp, catalog và driver, A/B cùng mở, P01/G01 và retry, payload xung đột, G02/L01, vượt cap, S01 rồi Close hai lần. Oracle S9 là A inactive run1/rev6, counts 2/1/1/1, bốn goal/hai unlock/năm receipt; B vẫn active run1/rev0/count0. Source, asset/graph đã dựng và hồ sơ từng mốc mới là sản phẩm bàn giao; hiện chưa có binary hoặc log engine được xác nhận.

Sáu lựa chọn trên không thay nhau: copy catalog không thay model theo instance; topo không chứng minh level cấp đủ item; ledger không xác thực nguồn sự kiện. Đổi sang tiêu thụ item, thưởng tự động hoặc hot reload là đổi hợp đồng, cần sửa validator/model/oracle chứ không chỉ nối callback.

**Tầng từ chối:** Actor kiểm context/catalog trước model; model xét active/RunId trước compiler. A đang active và catalog có cycle không có cùng oracle với Build riêng. Sau Close, Start với cycle trả false/OutRunId=0, giữ run1/rev6; driver chỉ đổi TicketA sau Start thành công. OutProgram bị Build reset khác với Program cũ bên trong model.

**Receipt và chủ thể:** Sau Close, Grant trả NO_ACTIVE_RUN trước ledger. Khi active, item lạ bị chặn trước lookup receipt, nên payload đổi sang ID không biết có thể trả UNKNOWN_ITEM thay vì RECEIPT_CONFLICT. Retry hợp lệ ở cap vẫn AlreadyApplied; lệnh lỗi mới không ghi receipt. A/B cùng run1 không trao quyền dùng lẫn ticket: caller phải giữ đúng host và nguồn event identity.

**Kết thúc:** Close giữ lịch sử trên host còn hợp lệ; EndPlay hạ quyền trước dọn. Snapshot đã copy không cho phép gọi nguồn cũ hoặc mở phòng từ policy hết hạn. Các nhánh này là phân tích source, chưa là chứng cứ runtime.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| Đổi ngôn ngữ làm mất vật phẩm | Nhãn dịch được dùng làm key, nên cùng vật phẩm bị nhận là hai định nghĩa | Lookup bằng ID ổn định; chỉ đổi DisplayName để trình bày |
| Import xong thiếu một goal | Chuyển mảng sang TMap trước kiểm trùng làm bản ghi sau thay bản ghi trước | Validate toàn mảng và namespace ID trước khi dựng index |
| Compare chưa đạt dù đủ thẻ | Duyệt mỗi goal một lần theo thứ tự tác giả khiến cha được xét sau con | Dùng GoalOrder đã biên dịch topo; giữ Compare đứng trước Glass trong fixture |
| Goal chờ nhau mãi | Graph vòng không có điểm bắt đầu, dù từng RequiredCount vẫn nằm trong cap | Từ chối cycle trước Start; không cấp thêm thẻ để chữa lỗi graph |
| Retry làm count tăng | Caller tạo ReceiptId mới cho cùng sự kiện, nên model hiểu đó là lần cấp khác | Giữ cùng identity cho cùng lần thử lại; event mới mới cấp receipt mới |
| Retry hợp lệ ở cap lại thất bại | Kiểm cap trước ledger khiến yêu cầu đã áp dụng bị coi là cấp thêm | Đối chiếu receipt/payload trước cap như Grant, trả AlreadyApplied mà không tăng |
| Widget hiện gấp đôi hoặc mở phòng sớm | UI tự cộng count theo callback thay vì dùng state hiện hành | Thay view từ snapshot; lệnh Grant và tính unlock chỉ ở model |
| A tăng thì B cũng tăng | Tiến độ đặt trong asset dùng chung hoặc hai host cùng dùng một model | Giữ Definition trong catalog, mỗi host sở hữu model riêng và ghi identity A/B |
| Studio mở khi chỉ có Compare | Bỏ điều kiện Any hoặc gộp All/Any thành một phép OR | Kiểm tất cả All và ít nhất một Any khi nhóm Any có phần tử |
| False bị retry vô hạn | Caller gộp stale run, conflict, cap và thiếu context thành lỗi tạm thời | Ghi diagnostic; sửa ticket/input/schema hoặc dừng ca theo đúng loại lỗi |
| Đóng bảng UI làm mất lượt | Teardown của reader bị gộp với Close/Start của luật | UI chỉ ngừng đọc; thao tác đóng lượt do chủ luật gọi có chủ đích |
| Build lỗi rồi dùng OutProgram cũ | Bỏ qua hợp đồng reset output, trong khi model mới là nơi giữ Program đã commit | Không tiêu thụ OutProgram sau false; phân biệt nó với snapshot model cũ |
| Hai host đều run1 nên dùng lẫn ticket | RunId là thế hệ local của model, không phải identity toàn game | Giữ reference host cùng ticket; kiểm chủ thể trước gửi lệnh |
| Validate Assets không báo catalog sai | Fixture chưa nối hook Editor, tên Build riêng không được tự phát hiện | Gọi compiler đúng cổng; chỉ nhận tích hợp Editor sau khi có adapter và ca riêng |

## 12. Bài thực hành độc lập

### Bài 1. Thứ tự nhận

Lượt mới nhận Pattern1, Sound1 rồi Glass2, ba receipt khác nhau. Cho counts, goals và unlock sau từng bước; vì sao không cần nhận Pattern lại?

### Bài 2. Retry và event mới

Đã có G01/Glass1 ở rev1. Gọi G01/Glass1, G01/Glass2, G02/Glass2. Cap3. Cho disposition, revision, Count sau mỗi lệnh.

### Bài 3. Tính khả thi

Item A cap2; X cần A2 và phụ thuộc Y; Y cần A1 và phụ thuộc X. Có A2 thì có được mở lượt không? Tách lỗi graph khỏi cap.

### Bài 4. Chung asset

A/B dùng cùng catalog. A có Glass2, B chưa nhận gì. Vì sao không lưu CompletedGoals vào catalog? Widget nên đọc từ đâu?

### Bài 5. All và Any

U1 có All={Glass}, Any={Sound,Label}; U2 có All rỗng, Any={Sound,Label}. Rule nào mở khi Glass+Label đạt? Khi chỉ Sound đạt? Vì sao không cho cả hai nhóm rỗng?

### Bài 6. Phạm vi test

Báo cáo nói “native test không cần widget đã pass nên asset cook, lưu qua restart và multiplayer đều xong”. Chỉ ra phạm vi có thể nhận và chứng cứ còn thiếu.

<details>
<summary>Đáp án bài thực hành</summary>

**1.** Pattern: 0/0/0/1, chưa goal/unlock. Sound: 0/1/0/1, chỉ Sound goal. Glass2: 2/1/0/1, thêm Glass+Compare, mở Balcony+Studio. Inventory không bị tiêu và schema tính cả item nhận trước prerequisite.

**2.** Retry true/AlreadyApplied, rev1/count1. Payload đổi false/NotApplied/RECEIPT_CONFLICT, giữ1/1. G02 mới true/Applied, rev2/count3. Không cộng lại amount của receipt cũ.

**3.** Không. Count nằm trong cap nhưng X↔Y có vòng prerequisite. Compiler từ chối trước khi có inventory; đủ vật phẩm không tạo điểm bắt đầu cho graph vòng.

**4.** Asset không có identity riêng của A/B. Model A có Glass goal/Balcony; B chưa có. Cấp widget reference host hiện hành rõ ràng, đọc snapshot; không chọn hàng đầu của danh sách global.

**5.** Glass+Label mở cả hai. Chỉ Sound mở U2, không U1. Hai nhóm rỗng dễ là config bị bỏ sót nên schema từ chối; mở sẵn cần chính sách riêng.

**6.** Chỉ nhận assertion thật của test/target đã ghi. Còn thiếu UHT/Blueprint, asset và map thực, Actor/UI, cook/packaged, persistence/restart và quyền/networking. Không widget không tự chứng minh headless.

</details>

## 13. Câu hỏi tự kiểm tra

1. ID, label và asset path có thay nhau được không?
2. Vì sao phát hiện trùng trước Add vào TMap?
3. Count đủ có bỏ qua prerequisite không?
4. AnyGoals rỗng nghĩa gì?
5. Retry ở cap vì sao vẫn AlreadyApplied?
6. Receipt khác có chứng minh lần nhặt khác?
7. Build thất bại có xóa Program cũ của model?
8. Close lặp có tăng revision?
9. Lịch sử sau Close có cho gọi host sau EndPlay?
10. Validator riêng có được Editor tự gọi?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. ID dùng cho quan hệ logic, label có thể dịch và path định vị asset; đổi cách trình bày không nên đổi vật phẩm mà model đang đếm.
2. Add cùng key có thể thay giá trị trước, khiến bằng chứng về hai bản ghi trùng biến mất. Kiểm mảng tác giả trước khi dựng index.
3. Không. Evaluate cần đủ count và mọi prerequisite đã đạt; topo bảo đảm cha được xét trước con, không bỏ điều kiện cha.
4. Không thêm ràng buộc OR; vẫn phải thỏa All. Nếu cả All/Any rỗng, validator từ chối vì schema không định nghĩa mở sẵn.
5. Receipt cùng payload được tìm trước cap, nên không có lượng mới cần cộng. Model trả AlreadyApplied và giữ revision/count.
6. Không. Hai chuỗi khác nhau chỉ là hai key mà model được gửi; caller phải xác định chúng có thật sự là hai sự kiện hợp lệ hay không.
7. Không. Start chỉ thay Program bằng Candidate khi Build thành công; OutProgram của lời gọi Build riêng lại đã bị reset nên không được đọc như kết quả hợp lệ.
8. Không. Close đầu tiên đổi active và tăng revision; Close đúng ticket khi đã đóng trả true mà không lặp side effect.
9. Không. Snapshot copy có thể còn đọc như lịch sử nhưng host đã EndPlay hết quyền; không dùng con trỏ cũ để dò lại nguồn.
10. Không. Cần hook IsDataValid hoặc validator tích hợp cùng bằng chứng Editor thực sự gọi nó; Build của fixture là đường riêng.

</details>

## 14. Checklist nghiệm thu

- [ ] ID duy nhất, không lookup bằng nhãn.
- [ ] Kiểm unknown, cap, duplicate và cycle.
- [ ] Compare vẫn đứng trước Glass trong dữ liệu thử.
- [ ] Retry không tăng count/revision.
- [ ] Vượt cap không ghi receipt.
- [ ] A/B cùng asset nhưng tiến độ riêng.
- [ ] UI không tự cộng hoặc cấp item.
- [ ] Run cũ bị chặn sau Start mới.
- [ ] Close khác EndPlay.
- [ ] Giữ NOT RUN cho cổng chưa có chứng cứ.
- [ ] Không nhận persistence/networking chưa thử.

## 15. Tài liệu tham khảo chính thức

- [Data Assets, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-assets-in-unreal-engine?application_version=5.6): Tạo instance Data Asset từ lớp native và biên soạn bộ định nghĩa, không phải lưu tiến độ riêng của khách.
- [FName, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/fname-in-unreal-engine?application_version=5.6): Tra quy tắc so sánh tên để kiểm ID trùng không phân biệt hoa thường; nhãn hiển thị vẫn có vai trò khác.
- [TMap, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/map-containers-in-unreal-engine?application_version=5.6): Tra khóa duy nhất, thay giá trị khi Add key trùng và Find để thiết kế bước validation trước index.
- [TSet, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/set-containers-in-unreal-engine?application_version=5.6): Tra membership và thứ tự lặp không ổn định; snapshot của fixture chủ động theo mảng định nghĩa.
- [Properties, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/unreal-engine-uproperties?application_version=5.6): Tra specifier và metadata cho field; không coi BlueprintReadOnly hay ClampMin là luật runtime hoàn chỉnh.
- [Data Validation, UE 5.6](https://dev.epicgames.com/documentation/unreal-engine/data-validation-in-unreal-engine?application_version=5.6): Tra các hook tích hợp Editor để phân biệt chúng với compiler được gọi tường minh của bài.
- [Write C++ Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): Tra macro Simple Automation Test và vị trí Private/Tests; không coi mã test là chứng cứ đã chạy.

Nguồn giải thích engine, không chứng nhận mã của bài đã chạy. Schema, compiler, ledger receipt, catalog bảo tàng và oracle là thiết kế học tập riêng.
