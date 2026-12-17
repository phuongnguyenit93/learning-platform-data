# Dùng Data Table, Row Handle và Curve cho dữ liệu theo bảng hoặc theo đường cong

> **Trọng tâm bài học:** Một dòng dữ liệu trả lời “đèn nào dùng bộ thông số nào”, còn một đường cong trả lời “mức trình bày thay đổi ra sao theo tiến độ”. **Nguyên tắc cốt lõi:** Tách định vị hàng, nội suy giá trị và trạng thái của từng bàn; đọc nguồn trong phạm vi ngắn rồi nhận một bản copy đã được kiểm tra, không biến địa chỉ mượn trong bảng thành trạng thái sống của cả phiên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn Data Table cho tập bản ghi cùng schema, Curve cho hàm số theo một miền đầu vào, và phân biệt hai trường hợp với dữ liệu runtime.
2. Khai báo row struct, tạo hai hàng có định danh rõ ràng và giải quyết một `FDataTableRowHandle` bằng đúng kiểu.
3. Đọc một hàng trong phạm vi ngắn, kiểm tra dữ liệu trước commit và sao chép phần cần dùng thay vì giữ địa chỉ mượn.
4. Ghi đơn vị của hai trục curve, tính được một mẫu tuyến tính và phân biệt nội suy với chính sách ngoài miền.
5. Tạo một ca xem trước có kết quả từ chối rõ ràng, giữ riêng lỗi yêu cầu với lỗi bộ dữ liệu.
6. Thu bằng chứng theo từng cổng: build, asset, lookup, số học và tích hợp; không xem một ảnh đèn sáng là bằng chứng cho mọi cổng.

## 1. Phạm vi và bài toán của phòng triển lãm

Bài thuộc chương **Dữ liệu gameplay**, module Unreal Engine với Blueprint và C++. Hai bàn A/B đọc cùng bảng định nghĩa nhưng giữ cấu hình và mẫu riêng. Đây là bộ xem trước tín hiệu cho triển lãm **ảo**, không điều khiển thiết bị ngoài đời.

Đầu ra `DisplayPercent` là phần trăm `0..100` để hiển thị số hoặc progress bar, không phải lumen, candela, lux hay độ sáng vật lý. Đèn trong game chỉ là minh họa tùy chọn.

Các nguồn được ghim rõ phiên bản: hướng dẫn UE 5.6, một số API 5.5 và FRichCurve 5.8. Đối chiếu header của engine thực tế trước khi tích hợp; không coi nguồn khác phiên bản là chứng nhận compile.

**Bằng chứng hiện có:** mã, graph và oracle bên dưới chưa được build, chạy PIE/Automation hoặc đóng gói trong Unreal. Mọi cổng thực thi bắt đầu ở **NOT RUN**.

Fixture không tự chạy đồng hồ: người thử gửi tuổi tuyệt đối như 1, 2, 4 giây. Nhờ đó có thể kiểm tra lookup và shape độc lập với scheduler. Playback tự động là phần mở rộng, không được suy ra từ các mẫu thủ công.

## 2. Ba công cụ và ba câu hỏi

### 2.1. Data Table: chọn bản ghi

Các cue cùng schema chứa caption, mức đỉnh, duration và envelope. Row struct mô tả cột; Row Name định danh hàng, không phải vị trí hiển thị. Pipeline Epic mô tả schema kế thừa `FTableRowBase`, với cột Name làm khóa nhập. [Data Driven Gameplay Elements — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine?application_version=5.6)

### 2.2. Row Handle: định vị, không chứa sẵn kết quả

`FDataTableRowHandle` kết hợp bảng và RowName; `GetRow<T>` giải quyết hàng theo kiểu C++, không bảo đảm hàng luôn còn tồn tại. Cùng RowName ở hai bảng khác nhau là hai lựa chọn. [FDataTableRowHandle — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FDataTableRowHandle?application_version=5.5)

### 2.3. Curve: quan hệ số theo miền

```text
x = tuổi mẫu / thời lượng, không đơn vị
gain = envelope(x), không đơn vị
DisplayPercent = PeakPercent × gain
```

`UCurveFloat` chứa `FRichCurve`; `GetFloatValue` đánh giá asset tại đầu vào. Fixture copy FloatCurve rồi Eval bản copy để shape đang dùng không tự đổi theo asset. [UCurveFloat — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Curves/UCurveFloat?application_version=5.5)

### 2.4. Runtime là lớp thứ tư

Snapshot giữ mẫu của từng bàn, không ghi tiến độ vào bảng. Không công cụ nào ở đây tự cung cấp SaveGame hoặc đồng bộ mạng. Curve Table tổ chức nhiều curve nhưng dùng loại handle khác Data Table.

## 3. Hợp đồng của GalleryCueLab

### 3.1. Dữ liệu cố định

Tạo một Float Curve tên `CV_CueEnvelope` với đúng bốn key:

| x, không đơn vị | gain, không đơn vị | Nội suy tới key kế |
| ---: | ---: | --- |
| 0 | 0 | Linear |
| 0,25 | 0,5 | Linear |
| 0,75 | 1 | Linear |
| 1 | 0 | Linear, dù không còn đoạn nội bộ tiếp theo |

Đặt Pre Infinity/Post Infinity về Constant để asset dễ đọc, nhưng runtime của bài còn chặn x trong `0..1` trước khi Eval. Không dùng thiết lập ngoài miền để lén kéo dài lượt.

Data Table `DT_ExhibitCues` có schema `FExhibitCueRow` và hai hàng:

| Row Name | Caption | PeakPercent | DurationSeconds | Envelope | bEnabled |
| --- | --- | ---: | ---: | --- | --- |
| FOCUS | Tập trung vào hiện vật | 80 | 4 | CV_CueEnvelope | true |
| QUIET | Chuyển cảnh nhẹ | 40 | 8 | CV_CueEnvelope | true |

Caption là dữ liệu trình bày; Row Name là dữ kiện lookup. Không dùng caption tiếng Việt làm khóa. Hai hàng dùng cùng envelope nhưng khác mức đỉnh và thời lượng, nên ở cùng tuổi giây chưa chắc có cùng gain.

### 3.2. Các miền hợp lệ do fixture đặt ra

Đây là quy định của sản phẩm mẫu, không phải giới hạn chung của engine:

- Caption sau Trim không được rỗng.
- `PeakPercent` hữu hạn, lớn hơn 0 và không vượt 100.
- `DurationSeconds` hữu hạn, nằm trong `0,1..60` giây.
- Envelope phải có `2..16` key.
- Key đầu đúng x=0, key cuối đúng x=1; cả hai đầu có gain=0.
- Mọi key có thời gian/gain hữu hạn, thời gian trong `0..1`, gain trong `0..1`.
- Hai key liên tiếp cách nhau hơn `0,00001` trên trục x.
- Mọi key dùng Linear hoặc Constant; Cubic bị từ chối trong phiên bản fixture này.
- Mẫu nhận tuổi tuyệt đối hữu hạn và không âm. Tuổi vượt thời lượng được chặn về x=1.
- Mỗi lệnh xem trước phải mang Generation hiện hành của chính bàn đó.

Vì sao từ chối Cubic? Không phải Cubic sai, mà oracle của bài cần một miền có thể rà dễ và không phải chứng minh mọi cực trị của tangent. Thêm Cubic là mở rộng chính sách dữ liệu cùng ca kiểm tra, không chỉ đổi một menu rồi giữ nguyên mọi kỳ vọng.

### 3.3. Trạng thái của bàn

| Phase | bHasConfig | Ý nghĩa |
| --- | --- | --- |
| Empty | false | Có bàn trong gameplay nhưng chưa có cấu hình chấp nhận |
| Ready | true | Có bản copy dữ liệu dùng được; có thể chưa từng lấy mẫu |
| Faulted | false | Đã phát hiện kết quả số học không hợp lệ khi lấy mẫu; quyền dùng cấu hình bị thu hồi |
| Closed | false | Actor đã đi vào EndPlay; không còn là endpoint dùng cho gameplay |

`bHasSample=false` khác với một mẫu hợp lệ có `DisplayPercent=0`. Sau Load, bàn Ready nhưng chưa có mẫu. Sau Preview tuổi 0, bàn có mẫu hợp lệ với gain 0. UI phải kiểm tra cờ, không dùng số 0 để đoán readiness.

### 3.4. Từ chối trước Eval khác lỗi số học

Load bị từ chối giữ cấu hình/mẫu cũ. Preview có ticket/tuổi sai reset output của lời gọi nhưng giữ LastSample trong State. Nếu tính toán hiện hành ra số không hữu hạn, EnterNumericFault mới chuyển Faulted, bỏ cấu hình và mẫu.

Không gộp mọi false thành “không đổi gì”. Caller giữ mã lỗi và đọc phase; nhánh phòng vệ số học chưa có bằng chứng đã chạy trong UE.

### 3.5. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Yêu cầu Load bằng Row Handle"] --> B{"Đúng context và còn Generation"}
    B -->|Không| R["Trả lỗi, giữ cấu hình cũ"]
    B -->|Có| C{"Bảng, schema và RowName đúng"}
    C -->|Không| R
    C -->|Có| D["Đọc hàng cục bộ, copy scalar và curve"]
    D --> E{"Validator chấp nhận toàn bộ candidate"}
    E -->|Không| R
    E -->|Có| F["Commit snapshot mới và tăng Generation"]
    F --> G["Ready, chưa có mẫu"]
    G --> H["Preview với tuổi và Generation"]
    H --> I{"Ticket và tuổi hợp lệ"}
    I -->|Không| J["Output lỗi rỗng, mẫu cũ không đổi"]
    I -->|Có| K["Chuẩn hóa tuổi, clamp x, Eval bản copy"]
    K --> L{"Kết quả hữu hạn"}
    L -->|Không| M["Faulted, bỏ cấu hình và mẫu"]
    L -->|Có| N["Commit mẫu có cờ hợp lệ"]
    N --> O["Widget chỉ đọc hoặc áp phần trình bày"]
```

Sơ đồ không mô tả tải async, không có transaction nhiều bàn và không biến hai lệnh Load/Preview thành một thao tác nguyên tử của engine. Bàn A có thể đã Load thành công trong khi B bị từ chối; driver phải giữ hai kết quả riêng.

## 4. Đọc curve bằng đơn vị và phép tính

### 4.1. Vì sao phải chuẩn hóa trước?

Với FOCUS, thời lượng D=4 giây. Tuổi t=2 giây cho x=0,5. Đoạn chứa x nằm giữa `(0,25;0,5)` và `(0,75;1)`:

```text
tỷ lệ trong đoạn = (0,5 - 0,25) / (0,75 - 0,25) = 0,5
gain = 0,5 + (1 - 0,5) × 0,5 = 0,75
DisplayPercent = 80 × 0,75 = 60
```

Đây là tính toán oracle trên dữ kiện đã định nghĩa, không phải số đo từ engine. Với QUIET, cùng t=2 giây cho x=0,25, gain=0,5 và đầu ra=20. Nếu cả hai bàn đều hiện 60, phải tìm xem bàn QUIET có dùng sai hàng, sai duration hay chỉ sao UI của A, không vội đổi key.

### 4.2. Nội suy và ngoài miền là hai quyết định

Ở đoạn đầu Linear, x=0,125 cho gain=0,25. Đổi riêng đoạn đầu sang Constant thì điểm giữa giữ mức của key đầu. Epic lưu ý interpolation của một key ảnh hưởng đoạn tới key tiếp theo. [Keys and Curves — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/keys-and-curves-in-unreal-engine?application_version=5.6)

Tuổi 6 với D=4 được clamp thành x=1, gain=0, end=true; không modulo, lặp lượt hay tăng Generation. API `FRichCurve::Eval` nhận đầu vào cùng default value, nhưng default0 không được che một curve rỗng: validator vẫn đòi dữ liệu. [FRichCurve::Eval — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Curves/FRichCurve/Eval?application_version=5.5)

Endpoint đúng chưa chứng minh shape đúng. Hai curve cùng bắt đầu/kết thúc ở0 vẫn có thể khác ở x=0,5. Giữ ca tại key, giữa key và ngoài duration; không lấy vài mẫu thưa để bảo đảm mọi tangent Cubic an toàn.

## 5. Sản phẩm mẫu: bộ xem trước GalleryCueLab

Dùng một project C++ Blank riêng cho bài, module minh họa tên `GalleryCueLab`. Thay `GALLERYCUELAB_API` bằng export macro thực nếu tên module khác. Không đổi tên lớp trong một tệp rồi giữ tên generated header cũ.

Ba tệp hoàn chỉnh là ExhibitCueRow.h, ExhibitCueStation.h và ExhibitCueStation.cpp trong Source/GalleryCueLab. Ghép dependency này vào Build.cs hiện có, không thay toàn file:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Không thêm UnrealEd/CurveEditor vào game target. Người học còn phải tạo CV_CueEnvelope, DT_ExhibitCues, Blueprint station, Blueprint driver và map L_GalleryCueLab. Widget tùy chọn chỉ đọc. Không cần tải Excel hoặc chạy macro; bảng chính tạo trực tiếp trong editor.

## 6. Row struct: schema không chứa tiến độ của bàn

### 6.1. ExhibitCueRow.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataTable.h"
#include "Curves/CurveFloat.h"
#include "ExhibitCueRow.generated.h"

USTRUCT(BlueprintType)
struct GALLERYCUELAB_API FExhibitCueRow : public FTableRowBase
{
    GENERATED_BODY()

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cue")
    FText Caption;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cue",
        meta = (ClampMin = "0.0", ClampMax = "100.0"))
    float PeakPercent = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cue",
        meta = (ClampMin = "0.1", ClampMax = "60.0", Units = "s"))
    float DurationSeconds = 0.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cue")
    TObjectPtr<UCurveFloat> Envelope = nullptr;

    UPROPERTY(EditAnywhere, BlueprintReadOnly, Category = "Cue")
    bool bEnabled = true;
};
```

Không có `CurrentAge`, `Generation`, `LastOutput` hay `bFinished` trong row. Các trường đó phụ thuộc bàn và lời gọi hiện hành. Nếu đặt chúng vào bảng, A/B có thể chia sẻ tiến độ ngoài ý định hoặc mã runtime sửa dữ liệu định nghĩa dùng chung.

Metadata Clamp chỉ giúp biên tập. Validator vẫn kiểm tra số thực và miền của chúng khi Load. Giá trị default 0 cố ý không tạo một cấu hình vô tình chạy được; thiếu dữ liệu phải bị phát hiện thay vì tự biến thành một lượt “thời lượng mặc định”.

### 6.2. Tham chiếu định nghĩa và địa chỉ mượn

Envelope là hard reference có chủ đích; fixture không hứa tải theo nhu cầu hay đo chi phí tải. Đổi sang soft pointer cần thêm quy trình Loading/thất bại, không chỉ thay kiểu rồi gọi Get.

Sau GetRow, mã chỉ đọc hàng cục bộ và tạo candidate. Epic khuyến cáo không cache con trỏ hàng/curve từ table vượt scope ngắn vì refresh/reimport có thể thay đổi dữ liệu. [Data Driven Gameplay Elements — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine?application_version=5.6)

Bài chọn snapshot ổn định: copy cả scalar và shape, chỉ đổi khi Load lại. Không pha scalar copy với shape live rồi gọi đó là cùng chính sách.

## 7. Station: một nơi nhận cấu hình và lấy mẫu

### 7.1. ExhibitCueStation.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Curves/RichCurve.h"
#include "Engine/DataTable.h"
#include "ExhibitCueRow.h"
#include "ExhibitCueStation.generated.h"

class USceneComponent;

UENUM(BlueprintType)
enum class ECuePreviewPhase : uint8
{
    Empty,
    Ready,
    Faulted,
    Closed
};

USTRUCT(BlueprintType)
struct GALLERYCUELAB_API FExhibitCueSample
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    bool bHasSample = false;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    int32 Generation = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float RequestedAgeSeconds = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float Alpha = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float Gain = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float DisplayPercent = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    bool bAtEnd = false;
};

USTRUCT(BlueprintType)
struct GALLERYCUELAB_API FExhibitCueState
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    ECuePreviewPhase Phase = ECuePreviewPhase::Empty;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    bool bHasConfig = false;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    int32 Generation = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    FName RowName = NAME_None;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    FString SourceTablePath;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    FText Caption;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float PeakPercent = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    float DurationSeconds = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Cue")
    FExhibitCueSample LastSample;
};

UCLASS()
class GALLERYCUELAB_API AExhibitCueStation : public AActor
{
    GENERATED_BODY()

public:
    AExhibitCueStation();

    UFUNCTION(BlueprintCallable, Category = "Cue")
    bool TryLoadCue(
        const FDataTableRowHandle& Selection,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Cue")
    bool PreviewAtSeconds(
        float AgeSeconds,
        int32 ExpectedGeneration,
        FExhibitCueSample& OutSample,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Cue")
    bool ClearCue(FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Cue")
    FExhibitCueState ReadState() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool CheckContext(FString& OutError) const;
    static bool ValidateCurve(
        const FRichCurve& Curve,
        FString& OutError);

    void EnterNumericFault();

    UPROPERTY(VisibleAnywhere, Category = "Cue")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(Transient)
    FExhibitCueState State;

    // Value-only copy; no UObject or DataTable row pointer is cached here.
    FRichCurve ActiveCurve;

    int32 LastIssuedGeneration = 0;
    bool bStarted = false;
    bool bEndingPlay = false;
};
```

State chứa dữ kiện của bàn và giá trị nhận diện nguồn theo chuỗi. `SourceTablePath` giúp chẩn đoán; nó không là lệnh tự tải bảng nếu bảng đã vắng. `ActiveCurve` là bản sao dữ liệu native, không cần một property UObject để giữ asset sống cho việc Eval về sau.

Getter trả snapshot theo giá trị. UI muốn mẫu mới phải đọc lại; không giữ reference Actor qua EndPlay.

### 7.2. ExhibitCueStation.cpp — context và validator

```cpp
#include "ExhibitCueStation.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"

AExhibitCueStation::AExhibitCueStation()
{
    PrimaryActorTick.bCanEverTick = false;
    SceneRoot = CreateDefaultSubobject<USceneComponent>(
        TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void AExhibitCueStation::BeginPlay()
{
    Super::BeginPlay();

    bEndingPlay = false;
    bStarted = IsInGameThread()
        && GetWorld()
        && GetWorld()->GetNetMode() == NM_Standalone;

    State = FExhibitCueState{};
    ActiveCurve.Reset();
    LastIssuedGeneration = 0;
}

bool AExhibitCueStation::CheckContext(FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("WRONG_THREAD");
        return false;
    }

    if (!bStarted || bEndingPlay || !GetWorld())
    {
        OutError = TEXT("NOT_ACTIVE_ENDPOINT");
        return false;
    }

    if (GetWorld()->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("STANDALONE_ONLY");
        return false;
    }

    return true;
}

bool AExhibitCueStation::ValidateCurve(
    const FRichCurve& Curve,
    FString& OutError)
{
    OutError.Reset();

    const TArray<FRichCurveKey>& Keys =
        Curve.GetConstRefOfKeys();

    if (Keys.Num() < 2 || Keys.Num() > 16)
    {
        OutError = TEXT("CURVE_KEY_COUNT");
        return false;
    }

    for (int32 Index = 0; Index < Keys.Num(); ++Index)
    {
        const FRichCurveKey& Key = Keys[Index];

        if (!FMath::IsFinite(Key.Time)
            || !FMath::IsFinite(Key.Value)
            || Key.Time < 0.0f
            || Key.Time > 1.0f
            || Key.Value < 0.0f
            || Key.Value > 1.0f)
        {
            OutError = TEXT("CURVE_KEY_DOMAIN");
            return false;
        }

        if (Index > 0
            && Key.Time - Keys[Index - 1].Time <= 0.00001f)
        {
            OutError = TEXT("CURVE_KEY_ORDER_OR_SPACING");
            return false;
        }

        if (Key.InterpMode != RCIM_Linear
            && Key.InterpMode != RCIM_Constant)
        {
            OutError = TEXT("CURVE_INTERP_NOT_SUPPORTED");
            return false;
        }
    }

    if (Keys[0].Time != 0.0f
        || Keys.Last().Time != 1.0f
        || Keys[0].Value != 0.0f
        || Keys.Last().Value != 0.0f)
    {
        OutError = TEXT("CURVE_ENDPOINT_CONTRACT");
        return false;
    }

    return true;
}
```

Accessor key chỉ được dùng cục bộ, không sửa qua const. [FRichCurve — API UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FRichCurve?application_version=5.8) Giới hạn số/spacing/interpolation là chính sách fixture. CheckContext còn kiểm tra Standalone, không đồng nhất authority với phạm vi hỗ trợ.

### 7.3. ExhibitCueStation.cpp — đọc hàng và commit candidate

Nối đoạn sau **trong cùng** `ExhibitCueStation.cpp`, sau validator. Không tạo thêm một implementation khác cho cùng lớp.

```cpp
bool AExhibitCueStation::TryLoadCue(
    const FDataTableRowHandle& Selection,
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (LastIssuedGeneration == MAX_int32)
    {
        OutError = TEXT("GENERATION_EXHAUSTED");
        return false;
    }

    const UDataTable* Table = Selection.DataTable.Get();

    if (!IsValid(Table))
    {
        OutError = TEXT("TABLE_UNAVAILABLE");
        return false;
    }

    if (Selection.RowName.IsNone())
    {
        OutError = TEXT("ROW_NAME_REQUIRED");
        return false;
    }

    if (Table->GetRowStruct() != FExhibitCueRow::StaticStruct())
    {
        OutError = TEXT("ROW_SCHEMA_MISMATCH");
        return false;
    }

    const FExhibitCueRow* Row =
        Selection.GetRow<FExhibitCueRow>(
            TEXT("GalleryCueLab.TryLoadCue"));

    if (!Row)
    {
        OutError = TEXT("ROW_NOT_FOUND");
        return false;
    }

    if (!Row->bEnabled)
    {
        OutError = TEXT("ROW_DISABLED");
        return false;
    }

    const FString CaptionText =
        Row->Caption.ToString().TrimStartAndEnd();

    if (CaptionText.IsEmpty())
    {
        OutError = TEXT("CAPTION_REQUIRED");
        return false;
    }

    if (!FMath::IsFinite(Row->PeakPercent)
        || Row->PeakPercent <= 0.0f
        || Row->PeakPercent > 100.0f)
    {
        OutError = TEXT("PEAK_OUT_OF_RANGE");
        return false;
    }

    if (!FMath::IsFinite(Row->DurationSeconds)
        || Row->DurationSeconds < 0.1f
        || Row->DurationSeconds > 60.0f)
    {
        OutError = TEXT("DURATION_OUT_OF_RANGE");
        return false;
    }

    UCurveFloat* CurveAsset = Row->Envelope.Get();

    if (!IsValid(CurveAsset))
    {
        OutError = TEXT("ENVELOPE_UNAVAILABLE");
        return false;
    }

    FRichCurve CandidateCurve = CurveAsset->FloatCurve;

    if (!ValidateCurve(CandidateCurve, OutError))
    {
        return false;
    }

    FExhibitCueState CandidateState;
    CandidateState.Phase = ECuePreviewPhase::Ready;
    CandidateState.bHasConfig = true;
    CandidateState.Generation = LastIssuedGeneration + 1;
    CandidateState.RowName = Selection.RowName;
    CandidateState.SourceTablePath = Table->GetPathName();
    CandidateState.Caption = Row->Caption;
    CandidateState.PeakPercent = Row->PeakPercent;
    CandidateState.DurationSeconds = Row->DurationSeconds;

    // No user callback, latent action or broadcast inside this commit.
    ActiveCurve = MoveTemp(CandidateCurve);
    State = MoveTemp(CandidateState);
    LastIssuedGeneration = State.Generation;

    OutError.Reset();
    return true;
}
```

Schema được so đúng struct; fixture không nhận lớp dẫn xuất ngầm. Row chỉ là địa chỉ mượn cục bộ, candidate giữ bản copy trước khi commit. MoveTemp không là transaction chống crash/cấp phát fatal: lời hứa giữ bản cũ áp dụng các nhánh return false được triển khai trước commit.

### 7.4. ExhibitCueStation.cpp — lấy mẫu và dọn

```cpp
bool AExhibitCueStation::PreviewAtSeconds(
    float AgeSeconds,
    int32 ExpectedGeneration,
    FExhibitCueSample& OutSample,
    FString& OutError)
{
    OutSample = FExhibitCueSample{};

    if (!CheckContext(OutError))
    {
        return false;
    }

    if (!State.bHasConfig
        || State.Phase != ECuePreviewPhase::Ready)
    {
        OutError = TEXT("NO_READY_CONFIG");
        return false;
    }

    if (ExpectedGeneration <= 0
        || ExpectedGeneration != State.Generation)
    {
        OutError = TEXT("STALE_OR_WRONG_GENERATION");
        return false;
    }

    if (!FMath::IsFinite(AgeSeconds) || AgeSeconds < 0.0f)
    {
        OutError = TEXT("AGE_OUT_OF_RANGE");
        return false;
    }

    const double RawAlpha =
        static_cast<double>(AgeSeconds)
        / static_cast<double>(State.DurationSeconds);

    const float Alpha = static_cast<float>(
        FMath::Clamp(RawAlpha, 0.0, 1.0));

    const float Gain = ActiveCurve.Eval(Alpha, 0.0f);

    if (!FMath::IsFinite(Gain))
    {
        EnterNumericFault();
        OutError = TEXT("NON_FINITE_EVAL");
        return false;
    }

    const float SafeGain = FMath::Clamp(Gain, 0.0f, 1.0f);
    const float Percent = State.PeakPercent * SafeGain;

    if (!FMath::IsFinite(Percent))
    {
        EnterNumericFault();
        OutError = TEXT("NON_FINITE_OUTPUT");
        return false;
    }

    FExhibitCueSample Candidate;
    Candidate.bHasSample = true;
    Candidate.Generation = State.Generation;
    Candidate.RequestedAgeSeconds = AgeSeconds;
    Candidate.Alpha = Alpha;
    Candidate.Gain = SafeGain;
    Candidate.DisplayPercent = Percent;
    Candidate.bAtEnd = AgeSeconds >= State.DurationSeconds;

    State.LastSample = Candidate;
    OutSample = Candidate;
    OutError.Reset();
    return true;
}

void AExhibitCueStation::EnterNumericFault()
{
    State.Phase = ECuePreviewPhase::Faulted;
    State.bHasConfig = false;
    State.LastSample = FExhibitCueSample{};
    ActiveCurve.Reset();
}

bool AExhibitCueStation::ClearCue(FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    State = FExhibitCueState{};
    State.Generation = LastIssuedGeneration;
    ActiveCurve.Reset();

    OutError.Reset();
    return true;
}

FExhibitCueState AExhibitCueStation::ReadState() const
{
    return State;
}

void AExhibitCueStation::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    bStarted = false;

    State.Phase = ECuePreviewPhase::Closed;
    State.bHasConfig = false;
    State.LastSample = FExhibitCueSample{};
    ActiveCurve.Reset();

    Super::EndPlay(EndPlayReason);
}
```

Tuổi rất lớn nhưng hữu hạn được tính tỷ lệ bằng double rồi clamp; không nhân thời gian thêm trong Eval. Hai phép clamp có trách nhiệm khác: clamp x ngăn chính sách extrapolation chen vào, clamp gain bảo vệ miền đầu ra của adapter. Không dùng clamp để tự nhận rằng một asset bị validator từ chối đã được sửa đúng.

Clear làm bàn trở lại Empty và bỏ mẫu, nhưng **không reset** bộ cấp Generation. Load FOCUS lần đầu ở A cấp 1; Clear rồi Load lại sẽ cấp 2. Nhờ vậy, ticket của cấu hình cũ không trở lại hợp lệ chỉ vì bàn đang dùng cùng RowName. Bàn B vẫn có bộ cấp riêng; số 1 của B không là ID toàn cục.

ReadState trả dữ liệu để caller game thread đọc khi Actor còn là endpoint hợp lệ. Không dùng việc getter const làm lời cho phép dereference Actor đã bị hủy hoặc đọc UObject tùy ý từ background thread.

### 7.5. Chính sách copy có đánh đổi

Giữ Row pointer là mượn bộ nhớ bảng. Copy row chứa UCurveFloat pointer chỉ tách scalar, shape vẫn là asset sống. Copy scalar cùng FRichCurve mới phù hợp snapshot của fixture này.

Mỗi bàn trả giá bằng dữ liệu key riêng; giới hạn 16 key giúp ca nhỏ và dễ rà. Không suy rộng thành copy mọi asset lớn. Bản copy này cũng không là version/migration bền qua cập nhật game; nếu cần tái hiện sau restart, thiết kế ID và version riêng.

## 8. Tạo bảng, curve và driver

### 8.1. Tạo curve bằng giá trị

Sau native compile, tạo Float Curve CV_CueEnvelope; nhập đúng bốn key mục 3.1, chọn từng key kiểm tra interpolation Linear và lưu. Không kéo hình gần đúng rồi nhận oracle. Key dư ngoài miền hoặc last key sai1 phải bị validator từ chối; không nới điều kiện để che asset sai.

### 8.2. Tạo Data Table

Tạo DT_ExhibitCues, chọn row structure ExhibitCueRow, thêm FOCUS/QUIET đúng mục 3.1 và gán cùng curve. Kiểm tra bEnabled, caption, Peak, Duration rồi lưu.

Không thấy struct thì dừng ở UHT/module/generated header. Chọn schema gần giống để tiếp tục không làm GetRow đọc đúng kiểu. Row Name là khóa bảng; không thêm cột Name lặp lại trong struct nếu chưa có nhu cầu thứ hai.

### 8.3. Đặt hai bàn

Tạo `BP_ExhibitCueStation` từ lớp native, không thêm Tick hay thuật toán tính gain. Đặt hai instance vào map L_GalleryCueLab, đổi nhãn editor thành CueStation_A và CueStation_B. Hai nhãn chỉ giúp bạn chọn reference trong phiên; chúng không tham gia thuật toán lookup.

Không cần mesh để kiểm chứng số học. Có thể thêm một mesh tĩnh làm dấu vị trí, nhưng mọi ca mẫu dùng instance reference rõ ràng, không tìm bàn theo khoảng cách hoặc phần tử đầu của Get All Actors.

Dùng hai bàn vì đó là ca quan trọng: cùng nguồn định nghĩa không được làm A/B chia sẻ mẫu cuối. Nếu chỉ thử một bàn, bạn chưa có bằng chứng cho tính tách biệt runtime.

### 8.4. Driver Blueprint chỉ gửi lệnh

Tạo Actor Blueprint `BP_CueDriver`, đặt đúng một instance trong map. Đặt Auto Receive Input thành Player 0 cho fixture Standalone. Các raw key event của driver chỉ là đường thử; không trộn với action mapping khác đang dùng cùng phím. Nếu bạn dùng một project có router input riêng, nối các lệnh dưới đây vào router ấy và ghi rõ thay đổi.

Biến instance-editable:

| Biến | Kiểu | Giá trị trong map |
| --- | --- | --- |
| StationA | BP_ExhibitCueStation object reference | CueStation_A |
| StationB | BP_ExhibitCueStation object reference | CueStation_B |
| FocusHandle | Data Table Row Handle | DT_ExhibitCues / FOCUS |
| QuietHandle | Data Table Row Handle | DT_ExhibitCues / QUIET |
| TicketA | Integer | 0 |
| TicketB | Integer | 0 |

Bốn function của driver:

**LoadA(Handle):**
- Kiểm tra IsValid StationA và StationA khác StationB.
- Gọi TryLoadCue với Handle, giữ bool và OutError.
- Nếu true, ReadState của A rồi lưu Generation vào TicketA.
- Nếu false, không tự sửa TicketA hay gọi Clear.
- PrintString một record gồm lệnh, bool, error và state A sau lời gọi.

**LoadB(Handle):** tương tự nhưng dùng đúng StationB/TicketB. Không tái sử dụng một biến ticket duy nhất cho cả hai.

**SampleA(Age):**
- Kiểm tra StationA, gọi PreviewAtSeconds(Age, TicketA).
- In bool/error của lời gọi.
- Chỉ đọc OutputSample như một mẫu thành công khi bool=true và bHasSample=true.
- In thêm ReadState.LastSample riêng, có nhãn “state đang giữ”. Khi lệnh bị từ chối, hai thứ này có thể khác nhau.

**DumpBoth():**
- Với mỗi bàn còn IsValid, in Phase, bHasConfig, Generation, RowName, Peak, Duration.
- In LastSample.bHasSample trước Alpha/Gain/Percent.
- Không gọi Preview trong Dump. Việc thu bằng chứng không được tự tạo một mẫu mới.

Blueprint không cần lập lại nội suy. Nếu bạn thấy graph chứa Lerp của hai key FOCUS, bạn đang kiểm tra một thuật toán khác với bản copy curve trong native.

### 8.5. Phím của vòng baseline

| Phím | Lệnh |
| --- | --- |
| 1 | LoadA(FocusHandle) |
| 2 | SampleA(1) |
| 3 | SampleA(2) |
| 4 | SampleA(3) |
| 5 | SampleA(4) |
| 6 | LoadA(QuietHandle) |
| 7 | LoadB(FocusHandle) |
| 8 | SampleB(2, TicketB), graph tương tự SampleA |
| 9 | ClearCue trên A, in bool/error; không sửa TicketB |
| 0 | DumpBoth |

Lúc BeginPlay của driver chỉ validate reference và in setup. Không tự Load cả hai rồi vẫn so với oracle “chưa có config”. Thả phím giữa các lần nhấn; dùng Started/Pressed một lần theo đường input bạn chọn, không gửi liên tục mỗi frame.

Nếu input chưa tới driver, kiểm tra focus, Auto Receive Input và bên đang xử lý cùng phím trước khi kết luận lookup hỏng. Chưa có lời gọi native thì chưa có phép thử GetRow.

### 8.6. View chỉ đọc và minh họa tùy chọn

View xét bHasConfig trước, bHasSample sau: Empty khác Ready chưa lấy mẫu, và cả hai khác mẫu hợp lệ bằng 0. Progress bar dùng DisplayPercent/100. Không gọi Load/Preview từ getter hiển thị.

Nếu thêm Point Light, định nghĩa riêng phép đổi phần trăm sang intensity và unit; exposure/material/môi trường còn ảnh hưởng ảnh. Không dùng ảnh sáng thay oracle số. Chủ tạo widget/timer hiển thị phải tự dọn nó khi kết thúc; station không biết tài nguyên bên ngoài và không tự dọn hộ.

## 9. Ma trận nghiệm thu theo đúng loại bằng chứng

### 9.1. Baseline đầu-cuối

Bắt đầu một map mới, hai bàn chưa được Load, driver đã xác nhận đúng hai reference. Các số trong bảng là oracle, không là log đã chạy. Dùng dung sai khoảng `0,0001` cho kết quả phần trăm ở fixture tuyến tính này; identity, Generation và cờ so sánh đúng kiểu của chúng.

| Mốc | Thao tác | Kỳ vọng A | Kỳ vọng B |
| --- | --- | --- | --- |
| S0 | DumpBoth | Empty, config=false, gen=0, sample=false | Empty, config=false, gen=0, sample=false |
| S1 | LoadA FOCUS | Ready, gen=1, peak=80, D=4, sample=false | Không đổi |
| S2 | SampleA tuổi 1/ticket1 | alpha=0,25; gain=0,5; output=40; end=false | Không đổi |
| S3 | SampleA tuổi 2/ticket1 | alpha=0,5; gain=0,75; output=60 | Không đổi |
| S4 | SampleA tuổi 3/ticket1 | alpha=0,75; gain=1; output=80 | Không đổi |
| S5 | SampleA tuổi 4/ticket1 | alpha=1; gain=0; output=0; end=true | Không đổi |
| S6 | LoadA QUIET | Ready, gen=2, peak=40, D=8, sample=false | Không đổi |
| S7 | SampleA tuổi 2/ticket2 | alpha=0,25; gain=0,5; output=20 | Không đổi |
| S8 | LoadB FOCUS | A vẫn QUIET/gen=2/output=20 | Ready, gen=1, sample=false |
| S9 | SampleB tuổi 2/ticket1 | A vẫn output=20 | alpha=0,5; gain=0,75; output=60 |
| S10 | ClearCue A | Empty, config=false, gen=2, sample=false | B vẫn Ready/gen=1/output=60 |

Cả A và B cùng đọc một Data Table không làm Generation thành bộ đếm chung. Ngược lại, con số generation giống nhau không đủ để phân biệt hai bàn: caller còn phải giữ đúng instance. Không chuyển TicketA sang B rồi xem việc số tình cờ bằng nhau là bằng chứng ticket được thiết kế toàn cục.

S10 không xóa FOCUS hoặc QUIET khỏi bảng. Nó chỉ bỏ quyền sử dụng và mẫu của A. Sau đó B vẫn phải đọc được mẫu đang giữ của mình. Nếu một thao tác Clear sửa row asset hoặc reset cả hai instance, sản phẩm không đáp ứng yêu cầu.

### 9.2. Các ca lookup và validation độc lập

Trước mỗi ca R, tạo A mới hoặc Load FOCUS rồi Sample tuổi 2 để có state trước rõ ràng. Ghi snapshot trước/sau; không cộng dồn mọi thay đổi lỗi vào cùng asset nguồn.

| Ca | Đầu vào được thay trong fixture riêng | Mã/nhánh kỳ vọng | Hậu điều kiện |
| --- | --- | --- | --- |
| R01 | Handle không có bảng | TABLE_UNAVAILABLE | Bản cũ của A giữ nguyên |
| R02 | Có bảng, RowName None | ROW_NAME_REQUIRED | Không cấp Generation |
| R03 | RowName NOT_IN_TABLE | ROW_NOT_FOUND | Không tự dùng FOCUS thay thế |
| R04 | Bảng có row struct khác | ROW_SCHEMA_MISMATCH | Không đọc theo bộ nhớ sai kiểu |
| R05 | Hàng bEnabled=false | ROW_DISABLED | Không chạy dù tên hàng đúng |
| R06 | Caption toàn khoảng trắng | CAPTION_REQUIRED | Không commit một nhãn rỗng |
| R07 | Peak=0 hoặc101 | PEAK_OUT_OF_RANGE | Không clamp row rồi nhận như hợp lệ |
| R08 | D=0 hoặc D=61 | DURATION_OUT_OF_RANGE | Không chia cho 0, không sửa D ngầm |
| R09 | Envelope None | ENVELOPE_UNAVAILABLE | Không dùng curve mặc định |
| R10 | Curve rỗng hoặc chỉ1 key | CURVE_KEY_COUNT | Không lấy default Eval làm thành công |
| R11 | Key cuối x=2 | CURVE_KEY_DOMAIN hoặc endpoint theo dữ kiện | Không nhân D thêm để che sai miền |
| R12 | Một key Cubic | CURVE_INTERP_NOT_SUPPORTED | Bản old vẫn dùng được |
| R13 | End gain=0,2 | CURVE_ENDPOINT_CONTRACT | Không báo tín hiệu kết thúc ở0 |
| R14 | Tuổi -1 ở cấu hình Ready | AGE_OUT_OF_RANGE | OutSample rỗng, LastSample cũ giữ nguyên |
| R15 | Ticket của cấu hình trước | STALE_OR_WRONG_GENERATION | Không Eval bằng cấu hình mới cho lệnh cũ |
| R16 | Preview sau Clear | NO_READY_CONFIG | Không hồi sinh curve đã bỏ |

R11 cần tách key x>1 bị domain bắt trước với last key x0,9 bị endpoint bắt. Metadata editor có thể ngăn tạo một số dữ liệu R07/R08: chỉ nhận đã thử khi input thực sự tới validator, không giả đã thử NaN chỉ bằng một chuỗi editor không nhận. Giữ NOT RUN cho nhánh chưa tạo được.

### 9.3. Các ca số học và chính sách copy

| Ca | Setup và thao tác | Kỳ vọng cần đối chiếu |
| --- | --- | --- |
| M01 | FOCUS, tuổi 0,5 | x=0,125; gain=0,25; output=20 |
| M02 | FOCUS, tuổi 6 | x=1; output=0; end=true; gen không đổi |
| M03 | QUIET, tuổi 4 | x=0,5; gain=0,75; output=30 |
| M04 | Curve riêng đổi đoạn đầu thành Constant, Load rồi tuổi 0,5 với FOCUS | gain=0, output=0, không dùng oracle Linear |
| M05 | Load FOCUS rồi sửa Peak trong nguồn, chưa Load lại | Peak đang giữ của A không đổi theo chính sách snapshot |
| M06 | Load lại dữ liệu đã lưu sau sửa | Cấp Generation mới, lấy scalar/shape của bản mới |
| M07 | A/B cùng FOCUS; chỉ Sample A | B vẫn sample=false |
| M08 | Lệnh Preview lỗi sau một mẫu hợp lệ | Output lỗi và state cũ được in riêng, không dùng nhầm output lỗi |

M05/M06 là ca cập nhật sandbox có điều kiện. Ghi lúc Load và source đã lưu thực tế; không suy mọi kiểu hot-reimport an toàn, không sửa ActiveCurve trực tiếp rồi gọi đó là kiểm chứng pipeline nội dung.

### 9.4. Phiếu chứng cứ chưa chạy

Một hồ sơ tối thiểu nên có dạng:

```json
{
  "caseId": "S3",
  "enginePatchBuild": null,
  "targetConfiguration": null,
  "map": "L_GalleryCueLab",
  "stationIdentity": null,
  "definition": {"table": "DT_ExhibitCues", "row": "FOCUS"},
  "input": {"ageSeconds": 2, "expectedGeneration": 1},
  "expected": {"success": true, "alpha": 0.5, "gain": 0.75, "displayPercent": 60},
  "evidence": {"nativeBuild": "NOT RUN", "assetValidation": "NOT RUN", "runtime": "NOT RUN", "observed": null}
}
```

`null` nghĩa chưa có quan sát, không phải giá trị0 đã đo. Khi build chưa đạt, giữ các cổng runtime ở NOT RUN. Khi S1 chưa Load thành công, S3 chưa có precondition; không chép expected của S3 vào log rồi báo gain đúng.

### 9.5. Cổng chứng cứ của đúng bộ bảng và đường cong

Bộ hồ sơ phải gắn với ba tệp source, dependency của module, curve và bảng đã lưu, hai station cùng driver/view ở mục 8. Ghi engine patch/build, target/configuration, NetMode, map, table path, row key và identity A/B; tên nhãn trong editor không thay thế instance thực. Các cổng dưới đây hiện đều **NOT RUN**.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler nhận ba tệp và binary tương ứng; đúng export macro, schema và dependency | NOT RUN |
| Asset đầu vào | Bốn key, interpolation từng đoạn, bEnabled/caption/peak/duration và đúng reference Envelope | NOT RUN |
| Lookup và commit | S0/S1 cùng R01–R13 ở ca độc lập, bool/error và state trước/sau; không lấy Preview làm bằng chứng Load | NOT RUN |
| Số học và miền | S2–S7, M01–M04 giữ tuổi, alpha, gain, phần trăm và cờ end của đúng ticket | NOT RUN |
| Độc lập và copy | S8–S10 cùng M05–M07 có hai identity, thời điểm source cập nhật và thời điểm mỗi bàn Load | NOT RUN |
| Lỗi và kết thúc | R14–R16/M08 phân biệt output lỗi với state đang giữ; driver/view ngừng dùng endpoint cũ | NOT RUN |

Build chưa đạt thì lưu lỗi đầu tiên và dừng trước runtime. Asset chưa lưu hoặc S1 chưa Ready thì chưa có precondition cho oracle S3; không sửa expected để khớp một bàn đang giữ hàng khác. R11 phải ghi rõ key ngoài miền hay endpoint thiếu, vì thứ tự validator quyết định mã lỗi. Nếu công cụ biên tập không cho tạo dữ kiện NaN hoặc một nhánh phòng vệ số học, ghi chưa thử nhánh ấy; không nhận nó đạt từ việc đã đọc guard.

M05/M06 chỉ có ý nghĩa khi đã ghi việc cập nhật source thực sự hoàn tất trong sandbox. Một ảnh row mới không tự chứng minh thời điểm A đã copy shape, còn cùng RowName không chứng minh nội dung cùng phiên bản. Dừng ở bước đầu lệch, giữ state và source path thực; không Load lại âm thầm rồi dùng kết quả sau đó làm bằng chứng cho snapshot cũ. Ca số học đúng cũng chưa nghiệm thu rendering, packaged asset hoặc mạng.

## 10. Curve Table và nhánh nhập dữ liệu

Khi nhiều hàm chung miền cần nằm cạnh nhau, có thể dùng Curve Table. Ví dụ CSV số học cho **nhánh riêng**, không thay DT_ExhibitCues của bài:

```csv
Name,0,0.25,0.75,1
Standard,0,0.5,1,0
Soft,0,0.25,0.5,0
```

Nhập thành Curve Table với Linear; cột sau Name là x, ô của mỗi hàng là y. Đây không phải schema FExhibitCueRow, không chứa Caption/Peak/Duration. Giữ file nguồn và quy tắc cập nhật rõ, tránh sửa cùng trường ở CSV lẫn editor rồi mất thay đổi khi Reimport.

Nếu chuyển sản phẩm, dùng `FCurveTableRowHandle` cho bảng curve/tên hàng; không thay tên kiểu trong một dòng rồi giữ nguyên mọi lookup/validator. API của handle này khác Data Table. [FCurveTableRowHandle — UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FCurveTableRowHandle?application_version=5.8)

Phải rà loại curve của bảng, typed API, cách báo thiếu hàng và chính sách copy. Duration/Peak vẫn cần nguồn cấu hình riêng. Không cache địa chỉ curve mượn; không biến hàng nghìn record “frame001” thành thay thế bắt buộc cho nội suy một hàm liên tục.

## 11. Lý do thiết kế và giới hạn mở rộng

Sáu lựa chọn cần giữ cùng nhau:

1. **RowName tách Caption:** đổi dịch thuật không đổi lookup; đổi khóa phải rà reference.
2. **Validation trước commit:** lựa chọn mới sai không xóa bản cũ; UI phải nói rõ lỗi mới và state còn giữ.
3. **Copy scalar cùng shape:** một snapshot nhất quán; sửa definition không tự cập nhật bàn đã Load.
4. **x chuẩn hóa:** nhiều duration dùng chung envelope; caller phải đổi t/D đúng đơn vị.
5. **Tuổi tuyệt đối:** oracle không phụ thuộc scheduler; chưa cung cấp playback/pause thật.
6. **Snapshot chỉ đọc:** UI không ghi đôi; hệ event-driven cần kênh cập nhật riêng.

Không dùng fallback để che lỗi: hàng đầu không là cấu hình mặc định được định danh, D=0→1 làm thay đổi luật, curve rỗng→0 làm mất cổng thiếu dữ liệu. Nếu sản phẩm chủ đích hỗ trợ fallback, trả kết quả phân loại cùng Requested/Resolved ID và lý do, không chỉ bool true.

Reimport cập nhật definition, SaveGame giữ dữ liệu bền, còn network công bố state giữa máy: ba trách nhiệm khác nhau. Không serialize Row pointer, không suy một Row Handle là transaction đồng bộ. Bài chưa kiểm chứng cook, packaged asset discovery, reconnect hay server authority. Từng kết luận cần cấu hình và bằng chứng riêng.

### 11.1. Bàn giao một vòng sử dụng và các nhánh từ chối

Baseline dùng đúng FOCUS=80/4 và QUIET=40/8 cùng envelope Linear của mục 3.1. Sản phẩm bàn giao là source, asset/graph đã dựng và hồ sơ S0–S10: A đi qua các mẫu FOCUS 40/60/80/0, nhận QUIET mới rồi ra 20; B nhận FOCUS riêng và ra 60; cuối cùng Clear A nhưng B vẫn giữ 60. Đây là các giá trị kỳ vọng, không phải log đã quan sát hoặc asset engine đã được tạo sẵn từ văn bản.

Sáu lựa chọn ở mục 11 giải quyết sáu trách nhiệm khác nhau. RowName giữ định danh nhưng không bảo đảm lookup thành công; validation nhận cả bộ nhưng không tự cập nhật một bàn đã Load; copy shape giữ ổn định nhưng tốn dữ liệu riêng. Chuẩn hóa x cho phép dùng lại envelope nhưng đòi ghi đơn vị; tuổi tuyệt đối giúp đối chiếu nhưng chưa tạo playback; snapshot chỉ đọc không tự thông báo thay đổi. Muốn đổi sang live definition, timeline hoặc fallback phải đổi hợp đồng và ca nghiệm thu, không chỉ nối thêm một getter.

**Ngoại lệ trước commit:** Load sai bảng, schema, hàng hoặc curve trả false trước khi thay ActiveCurve/State; TicketA chỉ đổi sau Load thành công như driver đã quy định. Preview lại kiểm tra readiness trước ticket, rồi mới kiểm tra tuổi: sau Clear, một lời gọi vừa stale vừa tuổi âm trả NO_READY_CONFIG, không phải AGE_OUT_OF_RANGE. Muốn nghiệm thu từng lỗi phải tạo đúng precondition, không bỏ guard hoặc đổi thứ tự validator để ép một diagnostic.

**Ngoại lệ sau tính toán:** Lỗi tuổi/ticket giữ LastSample cũ trong State nhưng reset OutSample của lời gọi. Nhánh NON_FINITE_EVAL hoặc NON_FINITE_OUTPUT hiện hành thu hồi cấu hình qua EnterNumericFault; metadata nhận diện cũ có thể còn để chẩn đoán, không được dùng thay bHasConfig/Phase. Clear hợp lệ bỏ cấu hình và giữ bộ cấp generation, trong khi EndPlay đóng endpoint. Không tự retry qua reference cũ hoặc dùng getter const làm phép dò Actor đã kết thúc. Những đường này mới được phân tích từ source, chưa có bằng chứng đã chạy trong Unreal.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện/cách làm sai | Nguyên nhân hoặc hệ quả | Hướng sửa có thể đối chiếu |
| --- | --- | --- |
| Handle có bảng nhưng Preview không chạy | RowName thiếu, sai schema hoặc Load đã bị từ chối | Ghi bool/error của Load trước; đối chiếu table path và row key |
| Cùng RowName cho ra cấu hình khác | Hai handle trỏ hai bảng khác nhau | In cả table path và row, không log riêng tên |
| GetRow trả null rồi vẫn đọc field | Nhầm lookup với bảo đảm tồn tại | Dừng ở ROW_NOT_FOUND, không dereference |
| A và B cùng đổi tuổi | State runtime bị cất trong shared row hoặc driver dùng chung reference | Giữ LastSample theo từng Actor; rà hai reference và hai ticket |
| Sửa row giữa chừng chỉ một phần thông số đổi | Scalar copy nhưng curve vẫn được đọc live | Chốt một chính sách; fixture copy cả scalar và shape |
| Tuổi 2 cho QUIET hiện60 | Dùng D=4/peak=80 của FOCUS hoặc UI đọc nhầm A | Đối chiếu RowName, D, Peak, alpha trước khi sửa curve |
| Mẫu tuyến tính sai dù key nhìn đúng | Interpolation của đoạn chưa đúng | Rà mode của key đầu đoạn và mẫu giữa đoạn |
| Key cuối x=2 nhưng code vẫn chấp nhận | Nhầm miền chuẩn hóa với giây | Giữ domain0..1 và đổi t/D ở caller |
| Thời lượng0 không báo lỗi | Chỉ dựa metadata, bỏ validator | Từ chối trước commit, không chia rồi chữa NaN |
| Curve rỗng hiện0 và bị xem hợp lệ | Default Eval che mất thiếu dữ liệu | Kiểm tra key count/schema trước khi nhận |
| Clear A làm mất cấu hình B | Driver hoặc mã sửa definition thay state A | Clear đúng instance và không ghi Data Table |
| Một lỗi Preview làm UI hiện0 như thành công | Caller dùng output mặc định mà bỏ bool/bHasSample | Tách output lỗi khỏi ReadState.LastSample |
| Rename hàng rồi nhiều handle hỏng | Định danh đã đổi, không là sửa caption | Rà reference/migration, không chọn hàng đầu làm thay thế |
| Đèn trông khác nhưng số mẫu đúng | Ảnh còn chịu pipeline trình bày | Giữ cổng số học và rendering riêng, ghi unit/exposure nếu mở rộng |
| Thử t=6 làm envelope lặp | Thêm modulo/extrapolation ngoài hợp đồng | Clamp x theo bài hoặc thay đặc tả và oracle một cách công khai |
| “Đạt mọi test” chỉ từ ảnh cuối | Không có chứng cứ từng cổng | Giữ case ID, precondition, output thực và NOT RUN cho phần chưa thử |

## 13. Bài thực hành độc lập

Làm các bài sau trước khi mở phần đáp án. Mỗi bài là một ca độc lập, không dùng kết quả cuối của bài trước làm trạng thái ban đầu nếu đề không nói vậy.

### Bài 1. Hai cấu hình, cùng tuổi

Dùng nguyên envelope Linear của mục 3.1. Cấu hình A có Peak 80/D=4; cấu hình B có Peak 40/D=8. Với tuổi 1 giây, tính alpha, gain và phần trăm của từng cấu hình. Chỉ rõ vì sao phép tính này chưa chứng minh asset trong engine được cấu hình đúng.

### Bài 2. Tìm dữ liệu bị trộn

A Load FOCUS thành công gen=1 rồi nhận mẫu tuổi 2. B chưa Load. Một bản sửa đặt LastSample làm biến static để “tiết kiệm copy”. Sau khi Sample A, UI B hiện60 dù bHasConfig=false. Hãy chỉ ra hai lỗi: lỗi lưu state và lỗi đọc UI. Việc sửa UI để ẩn số có đủ sửa kiến trúc không?

### Bài 3. Handle không tự sửa tên hàng

A đang Ready/gen=3 với một mẫu hợp lệ. Người thiết kế tạo handle Table=DT_ExhibitCues, RowName=FOCUS_OLD; bảng chỉ có FOCUS/QUIET. Nêu kết quả TryLoadCue, hậu điều kiện của A và việc driver có nên đổi TicketA hay tự gọi Clear không. Đề xuất thông tin cần log để phân biệt sai bảng với sai hàng.

### Bài 4. Nội suy hay ngoài miền?

Một bản curve mới có key `(0,0),(0,25,0,5),(0,75,1),(1,0)` nhưng đoạn đầu Constant. Với FOCUS/D=4, tính đầu ra ở tuổi 0,5 giây. Sau đó xét tuổi 6 giây. Chỉ rõ hai quyết định khác nhau đã tạo hai kết quả ấy và ca nào còn khớp oracle Linear ban đầu.

### Bài 5. Scope của snapshot

A Load FOCUS/peak=80; sau đó source row được sửa thành peak=50 nhưng A chưa Load lại. B Load sau thay đổi. Cả hai Preview tuổi 2 với ticket đúng. Giả sử việc cập nhật definition đã thực sự hoàn tất trong sandbox, tính đầu ra A/B theo chính sách fixture. Có cần sửa curve để “đồng bộ” hai bàn không?

### Bài 6. Rà một đề xuất fallback

Một đồng nghiệp đề xuất: “Nếu bảng thiếu row thì đọc hàng đầu; nếu D=0 thì thay bằng 1; nếu curve rỗng thì output=0; như vậy game không lỗi.” Phân loại ba thay đổi ấy với hợp đồng hiện tại, nêu một rủi ro của mỗi thay đổi và đề xuất kết quả trả về nếu sản phẩm thật chủ đích hỗ trợ fallback. Không viết một bool luôn true để che lỗi.

## 14. Câu hỏi tự kiểm tra

1. Row Name và caption có thể thay thế nhau làm định danh mà không đổi hợp đồng không?
2. Một handle có DataTable khác null chứng minh điều gì, và chưa chứng minh điều gì?
3. Vì sao con trỏ Row không được giữ làm field lâu dài trong fixture?
4. Copy row có UCurveFloat pointer có giống copy toàn bộ FRichCurve không?
5. Với curve chuẩn hóa, đầu vào Eval phải là2 hay0,5 khi t=2/D=4?
6. Validator của bài từ chối Cubic có nghĩa engine không hỗ trợ Cubic không?
7. Load thành công nhưng bHasSample=false có mâu thuẫn không?
8. Preview trả false thì LastSample trong state luôn bị xóa không?
9. Clear rồi Load cùng RowName có nên dùng lại Generation cũ không?
10. Một lượt PIE đúng số có chứng minh packaged/network/độ sáng vật lý đúng không?

## 15. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** A: alpha=1/4=0,25, gain=0,5, output=40. B: alpha=1/8=0,125; ở nửa đoạn đầu nên gain=0,25, output=10. Đây là phép tính từ oracle đã cho. Muốn xác nhận asset phải đối chiếu key/interpolation, hàng đã resolve và mẫu runtime của đúng phiên; số học trên giấy không cung cấp log ấy.

**Bài 2.** Static làm mọi instance dùng chung nơi giữ mẫu; nó trái yêu cầu mỗi bàn có trạng thái riêng. UI còn bỏ qua bHasConfig/bHasSample nên hiển thị dữ kiện không có nghĩa với B. Ẩn số chỉ sửa biểu hiện, không làm state tách biệt. Cần bỏ state static và giữ mẫu trong instance, đồng thời giữ cổng readiness ở view.

**Bài 3.** TryLoad trả false/ROW_NOT_FOUND sau khi schema và row key đã qua các kiểm tra trước tương ứng. A giữ bản gen=3 cùng mẫu cũ; driver không đổi TicketA và không Clear ngầm. Log table path, requested RowName, bool/error và snapshot trước/sau. Chỉ log FOCUS_OLD không phân biệt được yêu cầu tới nhầm bảng.

**Bài 4.** Tuổi 0,5 cho x=0,125; đoạn đầu Constant giữ gain=0 nên output=0, khác oracle Linear là20. Tuổi 6 bị clamp x=1, gain=0, end=true, vẫn cho output=0. Kết quả đầu đến từ nội suy của đoạn; kết quả sau đến từ chính sách miền và endpoint. Không dùng việc cả hai đều0 để nói ca Constant và ca quá hạn là cùng một đường.

**Bài 5.** A giữ peak=80 và bản curve đã copy, nên ở tuổi 2 output=60. B nhận peak=50 nên output=37,5. Hai kết quả đúng chính sách snapshot; không sửa curve. Muốn A dùng definition mới phải Load lại có chủ đích, nhận Generation mới, rồi gửi lệnh với ticket đó. Đây là ca nội dung cập nhật có điều kiện, không chứng minh mọi kiểu hot-reimport an toàn.

**Bài 6.** Hàng đầu không phải fallback được định danh; sắp xếp bảng có thể đổi ý nghĩa. D=0→1 đổi thời lượng và che lỗi schema/definition. Curve rỗng→0 biến thiếu dữ liệu thành “mẫu hợp lệ tắt”, mất cổng chẩn đoán. Sản phẩm hỗ trợ fallback nên trả kết quả phân loại rõ, giữ Requested/Resolved ID, lý do, version và khả năng dùng fallback. Cấu hình gốc sai không tự trở thành hợp lệ chỉ vì màn hình không crash.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Row Name là khóa trong bảng, caption là dữ liệu trình bày. Đổi caption không nên làm handle đổi mục tiêu.
2. Chỉ cho thấy handle đang chứa một tham chiếu bảng ở lần đọc; còn phải kiểm tra object, schema, tên hàng, tồn tại và validation nội dung.
3. Đó là địa chỉ mượn của bảng, không là snapshot sở hữu riêng. Reimport/refresh có thể làm giả định cache sai; fixture copy phần cần dùng trong scope ngắn.
4. Không. Pointer vẫn liên hệ asset sống, còn copy FRichCurve tạo dữ liệu shape riêng cho bàn. Cả hai đều có trường hợp dùng, nhưng oracle phải theo chính sách đã chọn.
5. 0,5. Trục curve trong ca là tiến độ không đơn vị, không phải giây; đưa2 sẽ rời miền đã định nghĩa.
6. Không. Đây là chính sách giới hạn của fixture để validator và oracle rõ ràng; hỗ trợ engine rộng hơn không tự mở quyền nhận trong sản phẩm này.
7. Không. Cấu hình đã được chấp nhận nhưng chưa có yêu cầu mẫu nào thành công; mẫu0 sau Preview tuổi 0 lại là dữ kiện hợp lệ khác.
8. Không. Lỗi trước Eval giữ mẫu cũ trong State nhưng output lời gọi lỗi reset. Lỗi số học hiện hành qua EnterNumericFault mới bỏ cấu hình/mẫu; caller đọc mã lỗi và phase.
9. Không. Bộ cấp không reset bởi Clear; ticket cũ phải không vô tình trỏ vào cấu hình mới. Ticket vẫn chỉ có nghĩa cùng đúng instance và phiên gameplay.
10. Không. Mỗi kết luận cần cổng tương ứng. Bài chỉ thiết kế fixture số học/lookup local; chưa có chứng cứ cho packaged, mạng hoặc đơn vị chiếu sáng vật lý.

</details>

## 16. Checklist nghiệm thu và áp dụng

- [ ] Phân biệt được bảng cue, Row Handle, curve asset và snapshot runtime.
- [ ] Đối chiếu đúng table path lẫn RowName, không dựa caption hoặc row order.
- [ ] Xác nhận schema của bảng là FExhibitCueRow trước khi nghiệm thu lookup.
- [ ] Ghi rõ PeakPercent, DurationSeconds và gain có các đơn vị khác nhau.
- [ ] Kiểm tra đủ bốn key, interpolation và endpoint thay vì nhìn hình gần giống.
- [ ] Chỉ dùng Row pointer trong scope ngắn; không sửa row trong gameplay của fixture.
- [ ] Chỉ ra bản copy scalar/curve và giải thích lúc nào nó được thay mới.
- [ ] Phân biệt Ready chưa có mẫu với một mẫu hợp lệ có output=0.
- [ ] Đối chiếu S0–S10 riêng cho A/B và giữ ticket theo đúng instance.
- [ ] Khi lệnh false, in output của lời gọi khác với state đang giữ.
- [ ] Thử nhánh từ chối ở fixture riêng và không đổi oracle để che asset sai.
- [ ] Không suy số đo số học thành chất lượng ảnh hoặc độ sáng vật lý.
- [ ] Ghi engine/target/configuration và giữ NOT RUN cho cổng chưa có bằng chứng.
- [ ] Dọn driver/view của phiên cũ; không tiếp tục dùng reference qua EndPlay.

## 17. Tài liệu tham khảo chính thức

Nguồn hỗ trợ hợp đồng API, không chứng nhận fixture đã build. Đối chiếu header bản engine thực tế khi khác mốc phiên bản.

1. [Data Driven Gameplay Elements — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/data-driven-gameplay-elements-in-unreal-engine?application_version=5.6): schema và dữ liệu mượn.
2. [FDataTableRowHandle — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FDataTableRowHandle?application_version=5.5): bảng, RowName, typed GetRow.
3. [UCurveFloat — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Curves/UCurveFloat?application_version=5.5): asset và FloatCurve.
4. [FRichCurve — UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FRichCurve?application_version=5.8): key/accessor.
5. [FRichCurve::Eval — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Curves/FRichCurve/Eval?application_version=5.5): đánh giá số.
6. [Keys and Curves — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/keys-and-curves-in-unreal-engine?application_version=5.6): interpolation.
7. [FCurveTableRowHandle — UE 5.8](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FCurveTableRowHandle?application_version=5.8): phân biệt GetCurve/GetRichCurve/GetSimpleCurve và hai overload Eval khi mở rộng sang Curve Table.

GalleryCueLab, bộ mã, miền phần trăm và mọi oracle là thiết kế học tập riêng; chỉ lượt thực thi có điều kiện được ghi mới cung cấp bằng chứng runtime.
