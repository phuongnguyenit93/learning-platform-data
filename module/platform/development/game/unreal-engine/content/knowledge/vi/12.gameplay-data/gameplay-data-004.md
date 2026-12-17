# Tải asset bất đồng bộ và xử lý trạng thái chưa sẵn sàng hoặc tải thất bại

> **Trọng tâm bài học:** Một quầy triển lãm đang tải hình xem trước chưa có quyền hiển thị kết quả, còn callback đã chạy chưa chắc mang kết quả của lựa chọn hiện tại. **Nguyên tắc cốt lõi:** Tách yêu cầu tải, quyền áp dụng, nguồn giữ asset và trạng thái để giao diện đọc; đừng để giao diện tự suy thành công từ việc một con trỏ vừa khác null.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lựa chọn soft reference, request đang hoạt động, asset resolve được và nội dung đã được quầy chấp nhận.
2. Xây dựng state machine có các pha Closed, Idle, Loading, Ready và Failed, với đầu ra xác định cho từng nhánh.
3. Cấp ticket cho mỗi request để kết quả cũ không ghi đè lựa chọn mới hoặc mở lại một quầy đã đóng.
4. Giữ asset bằng property trong giai đoạn sử dụng và dọn đúng handle, component, property khi đổi lựa chọn.
5. Thiết kế giao diện chỉ đọc snapshot, phân biệt lỗi thiết lập với lỗi tải, có đường thử lại do người dùng chủ động.
6. Tách test model với callback giả lập khỏi chứng cứ thực về loader, asset, cook và hình ảnh.

Bài thuộc chương **Dữ liệu gameplay**, trong module Unreal Engine với Blueprint và C++. Sản phẩm mẫu là quầy xem trước hiện vật ảo, không có tải từ URL ngoài, plugin tải về, nội dung do khách gửi, thanh toán, phần thưởng hay gameplay chiến đấu.

## 1. Phạm vi kỹ thuật và điều chưa được chứng minh

Mốc tích hợp là C++ Blank UE 5.6, module `GalleryAsyncLab`, một người Standalone. API loader bên dưới được đối chiếu ở tài liệu **5.5**, hướng dẫn pointer/Automation ghim **5.6**; cần so header engine thực trước khi build. Tất cả mã và ma trận **chưa được chạy trong Unreal**.

Mọi API quầy thuộc game thread, nội dung nằm trong project và do người thiết kế chọn. Caller chỉ gửi ID, không gửi path ngoài. Bài không tải level, không tạo thread ứng dụng, không dùng Primary Asset/bundle, không cache song song, không tự retry/timeout, không ép GC và không bảo đảm hot-unload module an toàn.

Source và recipe chưa là asset hay binary đã nghiệm thu. Mọi cổng bắt đầu bằng NOT RUN; không dùng việc đọc guard thay cho compiler, loader, cook hoặc ảnh render.

## 2. Bốn sự thật cần được ghi riêng

| Sự thật | Biểu diễn trong fixture | Điều chưa được chứng minh |
| --- | --- | --- |
| Đã chọn nội dung | Soft reference trong Choice | Có trong output packaged |
| Đã nhận request | Ticket và Loading của model | Loader đã thành công |
| Còn giữ request | ActiveHandle | Kết quả còn quyền áp dụng |
| Đã chấp nhận nội dung | Ready và component/property | Camera/render đã thấy hình |

`Get()` chỉ resolve đối tượng đang có; nó không yêu cầu tải. Soft reference giữ lựa chọn, property mạnh giữ kết quả đang dùng; xem [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

Callback phải qua ba cổng: ticket còn Loading hiện hành, soft reference đã chụp resolve ra mesh, component nhận đúng mesh. Callback chạy không đủ để kết luận Ready; hướng dẫn [Asynchronous Asset Loading, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asynchronous-asset-loading-in-unreal-engine?application_version=5.6) cũng kiểm tra asset sau completion.

Loading là state ứng dụng, không là phần trăm đĩa. Asset mở trong Editor có thể đã nằm trong bộ nhớ; callback nhanh không chứng minh cold load. UI không được chạy thanh phần trăm theo thời gian hoặc bỏ Loading từ một con trỏ tình cờ đang hợp lệ.

## 3. Sản phẩm mẫu: quầy GalleryAsyncPreview

### 3.1. Nội dung cố định

Tạo hai Static Mesh asset riêng trong project:

| ID được phép gửi | Asset do người học chuẩn bị | Ý nghĩa trên quầy |
| --- | --- | --- |
| A | `/Game/GalleryAsync/SM_PreviewA` | Mẫu hình học bình gốm hoặc hình khối A |
| B | `/Game/GalleryAsync/SM_PreviewB` | Mẫu hình học giỏ hoặc hình khối B |

Có thể duplicate hai mesh hình học đơn giản vào đúng thư mục riêng. Tên và đường dẫn ở bảng là **dữ kiện fixture do bài đề xuất**, không phải asset mặc định được bảo đảm tồn tại trong engine. Chọn chúng bằng picker trong Blueprint defaults. Không gõ một đường dẫn Internet hoặc lấy nội dung ngoài danh sách.

A và B phải là hai asset khác nhau để việc đổi kết quả dễ đối chiếu. Chất lượng mỹ thuật không ảnh hưởng luật; không dùng một cảnh lớn để cố làm tải chậm. Fixture không cần material riêng, texture lớn, Niagara hoặc file do khách gửi.

### 3.2. Các pha và đầu ra

| Pha | Ticket trong snapshot | Mesh của component | Nội dung UI được phép nói |
| --- | --- | --- | --- |
| Closed | 0 | Rỗng và ẩn | Quầy đã đóng |
| Idle | 0 | Rỗng và ẩn | Chọn A hoặc B |
| Loading | Ticket dương hiện hành | Rỗng và ẩn | Đang chờ ID hiện hành |
| Ready | Ticket đã nhận thành công | Mesh đúng kết quả, hiện | Đã có bản xem trước của ID đó |
| Failed | Ticket đã thất bại | Rỗng và ẩn | Không mở được bản xem trước, kèm mã lỗi |

“Hiện” trong bảng là cờ component của fixture. Nó chưa chứng minh đối tượng nằm trước camera, có ánh sáng phù hợp hoặc được renderer vẽ như mong muốn.

Khi yêu cầu mới hợp lệ được nhận, kết quả cũ bị dọn ngay. Đây là chính sách **clear-then-load**, không phải “giữ ảnh cũ tới khi ảnh mới sẵn sàng”. Đánh đổi là có thể có khoảng trống, đổi lại UI không thể hiển thị mesh A dưới nhãn “đang mở B” mà không nói rõ đó là nội dung cũ.

### 3.3. Bất biến

1. Chỉ Actor sở hữu fixture mới được thay component và model.
2. Caller gửi ID, không được truyền con trỏ kết quả hoặc tự hoàn tất model của Actor.
3. Mỗi request được nhận cấp một ticket mới; request bị từ chối trước nhận không cấp ticket.
4. Chỉ pha Loading và ticket trùng mới được nhận completion.
5. Một ticket đã Ready hoặc Failed không nhận completion lần hai.
6. Đóng quầy thu quyền nhận trước khi cancel handle và dọn display.
7. Mở lại không reset bộ cấp ticket. Kết quả từ trước lần đóng không thể trùng ticket mới.
8. Không có callback tùy ý của UI chen vào giữa các bước commit của fixture.

### 3.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Caller gửi ID A hoặc B"] --> B{"Đúng context và cấu hình"}
    B -->|Không| C["Trả lỗi không thay request cũ"]
    B -->|Có| D{"Model nhận request mới"}
    D -->|Không| C
    D -->|Có| E["Ticket mới và Loading"]
    E --> F["Cancel phần cũ, dọn component"]
    F --> G["Tạo và lưu handle stalled"]
    G --> H{"Handle hợp lệ"}
    H -->|Không| I["Failed, không có mesh"]
    H -->|Có| J["Bắt đầu tải"]
    J --> K["Callback mang ticket và soft ref đã chụp"]
    K --> L{"Ticket vẫn Loading hiện hành"}
    L -->|Không| M["Bỏ qua, không chạm request mới"]
    L -->|Có| N{"Mesh resolve và áp dụng được"}
    N -->|Không| I
    N -->|Có| O["Property mạnh rồi Ready"]
    O --> P["Release handle của request xong"]
    E -->|Đóng hoặc EndPlay| Q["Model Closed rồi cancel và dọn"]
    O -->|Đóng| Q
```

Hai cạnh đóng biểu diễn một lệnh riêng có thể tới ở giai đoạn tương ứng. Chúng không yêu cầu loader phải chậm hoặc callback phải chạy trước. Stalled chỉ giúp sắp xếp quyền sở hữu handle trước khi bắt đầu tải; nó không là bộ mô phỏng độ trễ.

## 4. Chuẩn bị module và tệp

Tạo project Blank C++, module minh họa `GalleryAsyncLab`. Dùng macro export `GALLERYASYNCLAB_API`; nếu project có tên khác, thay macro nhất quán bằng macro của module thật. Đặt generated include cuối danh sách include của header có reflection.

Danh mục đủ cho ca:

```text
Source/GalleryAsyncLab/
  GalleryAsyncLab.Build.cs
  Public/
    GalleryPreviewTypes.h
    GalleryPreviewModel.h
    GalleryAsyncPreviewStand.h
  Private/
    GalleryAsyncPreviewStand.cpp
    Tests/
      GalleryPreviewModelTest.cpp
```

Trong Build.cs hiện có, bảo đảm dependency cơ bản:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Không thay toàn bộ Build.cs của project bằng đoạn ba dòng trên; đây là đoạn cần ghép vào constructor của module. Test bên dưới dùng hạ tầng Automation của Core, không thêm dependency Editor chỉ để gọi test model. UMG của widget tùy chọn được dựng bằng Blueprint; source Actor không phụ thuộc UMG.

## 5. Kiểu dữ liệu và model không biết loader

### 5.1. GalleryPreviewTypes.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/SoftObjectPtr.h"
#include "GalleryPreviewTypes.generated.h"

class UStaticMesh;

UENUM(BlueprintType)
enum class EGalleryPreviewPhase : uint8
{
    Closed,
    Idle,
    Loading,
    Ready,
    Failed
};

USTRUCT(BlueprintType)
struct FGalleryPreviewSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Preview")
    EGalleryPreviewPhase Phase = EGalleryPreviewPhase::Closed;

    UPROPERTY(BlueprintReadOnly, Category = "Preview")
    int32 Ticket = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Preview")
    FName ChoiceId = NAME_None;

    UPROPERTY(BlueprintReadOnly, Category = "Preview")
    FName Failure = NAME_None;
};

USTRUCT(BlueprintType)
struct FGalleryPreviewChoice
{
    GENERATED_BODY()

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Preview")
    FName Id = NAME_None;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Preview")
    TSoftObjectPtr<UStaticMesh> Mesh;
};
```

### 5.2. GalleryPreviewModel.h

Model sau chỉ quản lý quyền áp dụng. Nó không nhận đường dẫn, không tự tạo UObject và không hứa tải được một asset.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GalleryPreviewTypes.h"

class FGalleryPreviewModel
{
public:
    bool Open(FName& OutError)
    {
        OutError = NAME_None;
        if (State.Phase != EGalleryPreviewPhase::Closed)
        {
            OutError = TEXT("ALREADY_OPEN");
            return false;
        }

        State = FGalleryPreviewSnapshot();
        State.Phase = EGalleryPreviewPhase::Idle;
        return true;
    }

    bool BeginRequest(
        FName ChoiceId, int32& OutTicket, FName& OutError)
    {
        OutTicket = 0;
        OutError = NAME_None;

        if (State.Phase == EGalleryPreviewPhase::Closed)
        {
            OutError = TEXT("CLOSED");
            return false;
        }
        if (ChoiceId.IsNone())
        {
            OutError = TEXT("EMPTY_CHOICE_ID");
            return false;
        }
        if (LastIssuedTicket == MAX_int32)
        {
            OutError = TEXT("TICKET_EXHAUSTED");
            return false;
        }

        const int32 NewTicket = ++LastIssuedTicket;
        State.Phase = EGalleryPreviewPhase::Loading;
        State.Ticket = NewTicket;
        State.ChoiceId = ChoiceId;
        State.Failure = NAME_None;
        OutTicket = NewTicket;
        return true;
    }

    bool CanComplete(int32 Ticket) const
    {
        return State.Phase == EGalleryPreviewPhase::Loading
            && Ticket > 0
            && State.Ticket == Ticket;
    }

    bool Complete(
        int32 Ticket, bool bSuccess, FName Failure)
    {
        if (!CanComplete(Ticket))
        {
            return false;
        }

        State.Phase = bSuccess
            ? EGalleryPreviewPhase::Ready
            : EGalleryPreviewPhase::Failed;
        State.Failure = bSuccess
            ? NAME_None
            : (Failure.IsNone()
                ? FName(TEXT("UNKNOWN_FAILURE"))
                : Failure);
        return true;
    }

    void Close()
    {
        State = FGalleryPreviewSnapshot();
    }

    FGalleryPreviewSnapshot Read() const
    {
        return State;
    }

private:
    FGalleryPreviewSnapshot State;
    int32 LastIssuedTicket = 0;
};
```

`Close` đặt Closed nhưng giữ `LastIssuedTicket`. Open mới không “trẻ hóa” lịch sử ticket trên cùng instance. Nếu ticket cuối là 7, mở lại rồi nhận B sẽ cấp 8. Khi bộ đếm hết miền, request mới bị từ chối trước sửa state; fixture không wrap về 1.

Một completion với `bSuccess=true` trong model test chỉ là input mà test chủ động truyền. Nó chứng minh gate của model, không chứng minh mesh đã được tải, kiểm tra kiểu hoặc gán vào component. Phần tiếp theo mới nối gate ấy với kết quả loader.

## 6. Actor điều phối: lưu handle trước khi bắt đầu tải

### 6.1. GalleryAsyncPreviewStand.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryPreviewModel.h"
#include "GalleryAsyncPreviewStand.generated.h"

class UStaticMesh;
class UStaticMeshComponent;
struct FStreamableHandle;

UCLASS()
class GALLERYASYNCLAB_API AGalleryAsyncPreviewStand : public AActor
{
    GENERATED_BODY()

public:
    AGalleryAsyncPreviewStand();

    UFUNCTION(BlueprintCallable, Category = "Preview")
    bool OpenPreview(FName& OutError);

    UFUNCTION(BlueprintCallable, Category = "Preview")
    bool RequestChoice(
        FName ChoiceId, int32& OutTicket, FName& OutError);

    UFUNCTION(BlueprintCallable, Category = "Preview")
    void ClosePreview();

    UFUNCTION(BlueprintPure, Category = "Preview")
    FGalleryPreviewSnapshot ReadPreview() const;

    UFUNCTION(BlueprintPure, Category = "Preview")
    FString DescribePreview() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Preview")
    TObjectPtr<UStaticMeshComponent> PreviewMesh;

    UPROPERTY(EditDefaultsOnly, Category = "Preview")
    TArray<FGalleryPreviewChoice> Choices;

    UPROPERTY(EditDefaultsOnly, Category = "Preview|Test")
    bool bEnableMissingFixture = false;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> LoadedMesh = nullptr;

    FGalleryPreviewModel Model;
    TSharedPtr<FStreamableHandle> ActiveHandle;

    bool bLifecycleStarted = false;
    bool bEndingPlay = false;

    bool CheckRuntime(FName& OutError) const;
    bool ValidateChoices(FName& OutError) const;
    bool ResolveChoice(
        FName Id,
        TSoftObjectPtr<UStaticMesh>& OutMesh,
        FName& OutError) const;

    void ClearDisplay();
    void CancelOwnedRequestAndClear();

    void OnAssetComplete(
        int32 ExpectedTicket,
        TSoftObjectPtr<UStaticMesh> CapturedMesh);

    void LogSnapshot(const TCHAR* Event) const;
};
```

### 6.2. Constructor, context và danh sách cho phép

```cpp
#include "GalleryAsyncPreviewStand.h"

#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/World.h"
#include "UObject/SoftObjectPath.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryAsyncPreview, Log, All);

AGalleryAsyncPreviewStand::AGalleryAsyncPreviewStand()
{
    PrimaryActorTick.bCanEverTick = false;

    PreviewMesh = CreateDefaultSubobject<UStaticMeshComponent>(
        TEXT("PreviewMesh"));
    SetRootComponent(PreviewMesh);
    PreviewMesh->SetMobility(EComponentMobility::Movable);
    PreviewMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PreviewMesh->SetGenerateOverlapEvents(false);
    PreviewMesh->SetVisibility(false, true);
}

bool AGalleryAsyncPreviewStand::CheckRuntime(
    FName& OutError) const
{
    OutError = NAME_None;
    if (!IsInGameThread())
    {
        OutError = TEXT("NOT_GAME_THREAD");
        return false;
    }
    if (!bLifecycleStarted || bEndingPlay)
    {
        OutError = TEXT("OUTSIDE_LIFECYCLE");
        return false;
    }

    const UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone
        || !HasAuthority())
    {
        OutError = TEXT("UNSUPPORTED_WORLD");
        return false;
    }
    if (!IsValid(PreviewMesh.Get())
        || GetRootComponent() != PreviewMesh.Get())
    {
        OutError = TEXT("INVALID_PREVIEW_COMPONENT");
        return false;
    }
    return true;
}

bool AGalleryAsyncPreviewStand::ValidateChoices(
    FName& OutError) const
{
    OutError = NAME_None;
    if (Choices.Num() != 2)
    {
        OutError = TEXT("EXPECTED_TWO_CHOICES");
        return false;
    }

    bool bFoundA = false;
    bool bFoundB = false;
    for (const FGalleryPreviewChoice& Choice : Choices)
    {
        if (Choice.Mesh.IsNull())
        {
            OutError = TEXT("EMPTY_CONFIGURED_PATH");
            return false;
        }
        if (Choice.Id == FName(TEXT("A")) && !bFoundA)
        {
            bFoundA = true;
        }
        else if (Choice.Id == FName(TEXT("B")) && !bFoundB)
        {
            bFoundB = true;
        }
        else
        {
            OutError = TEXT("DUPLICATE_OR_UNKNOWN_CONFIGURED_ID");
            return false;
        }
    }

    if (!bFoundA || !bFoundB
        || Choices[0].Mesh.ToSoftObjectPath()
            == Choices[1].Mesh.ToSoftObjectPath())
    {
        OutError = TEXT("CHOICES_NOT_DISTINCT");
        return false;
    }
    return true;
}

bool AGalleryAsyncPreviewStand::ResolveChoice(
    FName Id,
    TSoftObjectPtr<UStaticMesh>& OutMesh,
    FName& OutError) const
{
    OutMesh.Reset();
    OutError = NAME_None;

    if (bEnableMissingFixture
        && Id == FName(TEXT("MISSING")))
    {
        OutMesh = TSoftObjectPtr<UStaticMesh>(
            FSoftObjectPath(TEXT(
                "/Game/GalleryAsync/SM_AbsentFixture.SM_AbsentFixture")));
        return true;
    }

    for (const FGalleryPreviewChoice& Choice : Choices)
    {
        if (Choice.Id == Id)
        {
            OutMesh = Choice.Mesh;
            return true;
        }
    }

    OutError = TEXT("CHOICE_NOT_ALLOWED");
    return false;
}

void AGalleryAsyncPreviewStand::BeginPlay()
{
    Super::BeginPlay();
    bLifecycleStarted = true;

    FName Error;
    if (!OpenPreview(Error))
    {
        UE_LOG(LogGalleryAsyncPreview, Warning,
            TEXT("Open rejected: %s"), *Error.ToString());
    }
}

bool AGalleryAsyncPreviewStand::OpenPreview(
    FName& OutError)
{
    OutError = NAME_None;
    if (!CheckRuntime(OutError)
        || !ValidateChoices(OutError))
    {
        return false;
    }
    if (!Model.Open(OutError))
    {
        return false;
    }

    CancelOwnedRequestAndClear();
    LogSnapshot(TEXT("Opened"));
    return true;
}
```

`ValidateChoices` kiểm tra cấu hình ở mức ID và đường dẫn, không tải hai mesh để xác nhận. Nếu nó gọi một hàm load đồng bộ trong preflight, thiết kế “chỉ tải khi chọn” đã bị thay đổi. Một path khác None vẫn có thể không resolve được trong output thực. Vì thế validation cấu hình và kết quả tải là hai cổng, không phải hai cách viết cùng một kiểm tra.

Nhánh `MISSING` dùng một **đường dẫn fixture cố định**, chỉ bật trong Blueprint ca lỗi riêng. Trước khi dùng, xác nhận project không có asset tại đường dẫn ấy. Nếu ai đã tạo asset trùng tên, ca không còn thỏa điều kiện và không được báo “loader không phát hiện lỗi”. Không xóa hoặc đổi tên asset thật của dự án để tạo lỗi. Không để tùy chọn thử lỗi bật trong Blueprint baseline.

### 6.3. RequestChoice: bool là đã nhận yêu cầu, không phải Ready

```cpp
bool AGalleryAsyncPreviewStand::RequestChoice(
    FName ChoiceId,
    int32& OutTicket,
    FName& OutError)
{
    OutTicket = 0;
    OutError = NAME_None;

    if (!CheckRuntime(OutError)
        || !ValidateChoices(OutError))
    {
        return false;
    }
    if (!UAssetManager::GetIfInitialized())
    {
        OutError = TEXT("ASSET_MANAGER_NOT_READY");
        return false;
    }

    TSoftObjectPtr<UStaticMesh> CapturedMesh;
    if (!ResolveChoice(ChoiceId, CapturedMesh, OutError))
    {
        return false;
    }
    if (CapturedMesh.IsNull())
    {
        OutError = TEXT("EMPTY_REQUEST_PATH");
        return false;
    }

    int32 Ticket = 0;
    if (!Model.BeginRequest(ChoiceId, Ticket, OutError))
    {
        return false;
    }

    OutTicket = Ticket;

    // Ticket mới đã làm completion cũ mất quyền trước cleanup.
    CancelOwnedRequestAndClear();

    TArray<FSoftObjectPath> Targets;
    Targets.Add(CapturedMesh.ToSoftObjectPath());

    FStreamableDelegate OnComplete =
        FStreamableDelegate::CreateUObject(
            this,
            &AGalleryAsyncPreviewStand::OnAssetComplete,
            Ticket,
            CapturedMesh);

    FStreamableManager& Streamable =
        UAssetManager::GetStreamableManager();

    ActiveHandle = Streamable.RequestAsyncLoad(
        Targets,
        OnComplete,
        FStreamableManager::DefaultAsyncLoadPriority,
        false,
        true,
        FString(TEXT("GalleryAsyncPreview")));

    if (!ActiveHandle.IsValid())
    {
        Model.Complete(
            Ticket, false, FName(TEXT("REQUEST_HANDLE_INVALID")));
        LogSnapshot(TEXT("Request accepted, handle invalid"));
        return true;
    }

    // Giữ một local handle khi Start có thể dẫn tới xử lý completion.
    TSharedPtr<FStreamableHandle> HandleToStart = ActiveHandle;
    HandleToStart->StartStalledHandle();

    LogSnapshot(TEXT("Request accepted"));
    return true;
}
```

Trong lời gọi trên, `bManageActiveHandle=false` để fixture tự giữ handle của request. `bStartStalled=true` để field `ActiveHandle` được gán trước khi bắt đầu. API [RequestAsyncLoad, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FStreamableManager/RequestAsyncLoad?application_version=5.5) công bố hai tùy chọn ấy; kiểm tra overload thực khi tích hợp, không tự đổi sang một struct tham số ở nhánh engine khác rồi coi đó là cùng code.

Có hai loại kết quả:

- `false`: request chưa được model nhận; `OutTicket=0`, `OutError` chỉ lý do. Nội dung/request trước không bị hàm này dọn.
- `true`: model đã cấp ticket; caller theo dõi snapshot. Có thể snapshot đã Failed vì không tạo được handle, hoặc vẫn Loading chờ callback. `OutError=None` không có nghĩa “mesh đã hiển thị”.

### 6.4. Completion: xác nhận kết quả rồi chuyển quyền giữ

```cpp
void AGalleryAsyncPreviewStand::OnAssetComplete(
    int32 ExpectedTicket,
    TSoftObjectPtr<UStaticMesh> CapturedMesh)
{
    if (!IsInGameThread())
    {
        UE_LOG(LogGalleryAsyncPreview, Error,
            TEXT("Completion rejected outside game thread"));
        return;
    }

    FName ContextError;
    if (!CheckRuntime(ContextError))
    {
        // Đóng quyền trước. Không cố dùng component/context đã mất.
        Model.Close();
        CancelOwnedRequestAndClear();
        UE_LOG(LogGalleryAsyncPreview, Warning,
            TEXT("Completion context closed: %s"),
            *ContextError.ToString());
        return;
    }

    if (!Model.CanComplete(ExpectedTicket))
    {
        UE_LOG(LogGalleryAsyncPreview, Log,
            TEXT("Ignored completion ticket=%d current=%d phase=%d"),
            ExpectedTicket,
            Model.Read().Ticket,
            static_cast<int32>(Model.Read().Phase));
        return;
    }

    // Chỉ lấy handle hiện hành sau cổng ticket.
    TSharedPtr<FStreamableHandle> FinishedHandle =
        MoveTemp(ActiveHandle);

    if (!FinishedHandle.IsValid())
    {
        ClearDisplay();
        Model.Complete(
            ExpectedTicket, false,
            FName(TEXT("MISSING_ACTIVE_HANDLE")));
        LogSnapshot(TEXT("Completion missing handle"));
        return;
    }

    UStaticMesh* Candidate = CapturedMesh.Get();
    if (!IsValid(Candidate))
    {
        ClearDisplay();
        Model.Complete(
            ExpectedTicket, false,
            FName(TEXT("MESH_UNAVAILABLE")));
        FinishedHandle->ReleaseHandle();
        LogSnapshot(TEXT("Load completed without usable mesh"));
        return;
    }

    // Có nguồn giữ reflected trước khi release handle tải.
    LoadedMesh = Candidate;
    PreviewMesh->SetStaticMesh(Candidate);

    if (PreviewMesh->GetStaticMesh() != Candidate)
    {
        ClearDisplay();
        Model.Complete(
            ExpectedTicket, false,
            FName(TEXT("DISPLAY_REJECTED")));
        FinishedHandle->ReleaseHandle();
        LogSnapshot(TEXT("Display rejected mesh"));
        return;
    }

    PreviewMesh->SetVisibility(true, true);
    Model.Complete(ExpectedTicket, true, NAME_None);
    FinishedHandle->ReleaseHandle();
    LogSnapshot(TEXT("Ready"));
}

void AGalleryAsyncPreviewStand::ClearDisplay()
{
    if (IsValid(PreviewMesh.Get()))
    {
        PreviewMesh->SetVisibility(false, true);
        PreviewMesh->SetStaticMesh(nullptr);
    }
    LoadedMesh = nullptr;
}

void AGalleryAsyncPreviewStand::CancelOwnedRequestAndClear()
{
    TSharedPtr<FStreamableHandle> OldHandle =
        MoveTemp(ActiveHandle);
    if (OldHandle.IsValid())
    {
        OldHandle->CancelHandle();
    }
    ClearDisplay();
}
```

Cổng ticket nằm **trước** thao tác lấy `ActiveHandle`. Nếu chuyển nó xuống sau MoveTemp, completion của A cũ có thể lấy nhầm handle B mới. Một dòng kiểm tra đúng nhưng đặt sai thứ tự vẫn phá quyền sở hữu.

`Candidate` là con trỏ local dùng trong đoạn đồng bộ ngắn. Trước khi release handle, Actor lưu property `LoadedMesh` và component nhận mesh. Không trả raw pointer ấy cho Widget cất nhiều frame. Fixture không có listener tùy ý gọi lại `RequestChoice` trong lúc `SetStaticMesh`/commit; thêm một điểm tái nhập vào đoạn này là đổi hợp đồng và phải rà lại quyền áp dụng sau điểm ấy.

`CancelHandle` và `ReleaseHandle` không là hai tên của cùng ý định. Theo [FStreamableHandle, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle?application_version=5.5), cancel thu hồi request của handle và chặn completion liên quan; release bỏ nhu cầu giữ nội dung của handle. Trong ca này, đổi lựa chọn/đóng dùng cancel, còn completion đã xử lý dùng release. Không suy rằng cancel dừng ngay mọi I/O chia sẻ hoặc release làm toàn engine bỏ asset.

### 6.5. Đóng quầy, readback và EndPlay

```cpp
void AGalleryAsyncPreviewStand::ClosePreview()
{
    if (!IsInGameThread())
    {
        return;
    }

    Model.Close();
    CancelOwnedRequestAndClear();
    LogSnapshot(TEXT("Closed"));
}

FGalleryPreviewSnapshot
AGalleryAsyncPreviewStand::ReadPreview() const
{
    return Model.Read();
}

FString AGalleryAsyncPreviewStand::DescribePreview() const
{
    const FGalleryPreviewSnapshot S = Model.Read();
    const bool bAssigned = IsValid(PreviewMesh.Get())
        && PreviewMesh->GetStaticMesh() != nullptr;
    const bool bVisible = IsValid(PreviewMesh.Get())
        && PreviewMesh->IsVisible();
    const bool bHandleActive = ActiveHandle.IsValid()
        && ActiveHandle->IsActive();

    return FString::Printf(
        TEXT("phase=%d ticket=%d choice=%s failure=%s ")
        TEXT("assigned=%d visible=%d retained=%d handleActive=%d"),
        static_cast<int32>(S.Phase),
        S.Ticket,
        *S.ChoiceId.ToString(),
        *S.Failure.ToString(),
        bAssigned ? 1 : 0,
        bVisible ? 1 : 0,
        IsValid(LoadedMesh.Get()) ? 1 : 0,
        bHandleActive ? 1 : 0);
}

void AGalleryAsyncPreviewStand::LogSnapshot(
    const TCHAR* Event) const
{
    UE_LOG(LogGalleryAsyncPreview, Log,
        TEXT("%s | %s"), Event, *DescribePreview());
}

void AGalleryAsyncPreviewStand::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    Model.Close();
    CancelOwnedRequestAndClear();
    bLifecycleStarted = false;

    Super::EndPlay(EndPlayReason);
}
```

Mã số phase dùng trong log: Closed=0, Idle=1, Loading=2, Ready=3, Failed=4. Blueprint đọc enum của snapshot để chọn giao diện, không nên parse chuỗi `DescribePreview`. Chuỗi này dành cho người thử giữ bằng chứng tại từng mốc.

`ReadPreview` và `DescribePreview` cũng phải được caller dùng trên game thread theo hợp đồng fixture. Việc một getter có const không biến nó thành API threadsafe, và một hàm BlueprintPure không làm việc đọc UObject từ thread bất kỳ thành hợp lệ.

## 7. Dựng quầy, driver và UI chỉ đọc

### 7.1. Source, Blueprint và map

1. Tạo đủ năm tệp, ghép dependency, sửa macro export cho module thật; build trước khi dựng ca.
2. Tạo `BP_GalleryAsyncStand`, Choices có đúng A/B trỏ hai mesh riêng. Giữ missing fixture tắt.
3. Không gán mesh sẵn vào component Blueprint; không thêm script khác ghi mesh/visibility.
4. Đặt đúng một quầy, scale1, vào `L_GalleryAsyncPreview`. Dùng camera cố định và ánh sáng đủ phân biệt A/B.
5. Lưu tất cả và mở phiên Standalone mới cho mỗi ca độc lập.

### 7.2. Driver PlayerController

Chọn một Blueprint Controller qua GameMode của map, không tạo Controller bằng tay. BeginPlay tìm đúng một Actor quầy cùng World; số lượng khác một thì ghi `SETUP_EXPECTED_ONE_STAND` và dừng. Không chọn phần tử đầu để che cấu hình sai.

| Phím Pressed | Gọi | Dữ kiện phải in |
| --- | --- | --- |
| 1 | RequestChoice(A) | bool, ticket, error, DescribePreview |
| 2 | RequestChoice(B) | Như trên |
| C | ClosePreview | Snapshot sau đóng |
| O | OpenPreview | bool/error và snapshot |
| P | Chỉ DescribePreview | Không tạo request |

O không tự reset: model chỉ Open từ Closed. Muốn bỏ lượt đang chờ, C rồi O là hai thao tác có chủ đích. Không gọi Request mỗi Tick. Nếu không thấy log nhận phím, kiểm tra focus/input trước khi quy lỗi cho loader.

### 7.3. Widget tùy chọn

Widget chỉ cần chữ phase/choice và diagnostic; dùng timer riêng 0,2 giây để Refresh, clear đúng timer khi Destruct. Mỗi Refresh đọc **một snapshot** rồi Switch enum: Closed đóng, Idle chọn, Loading chờ ID, Ready có nội dung, Failed có thông báo/nút thử lại. Không parse chuỗi Describe, không tăng count khi đọc Ready và không gọi lại request trong Refresh.

Timer chữ không là progress loader. Giao diện có nút/focus cần chính sách input riêng. Khi thêm event-driven update sau này, phải đọc snapshot ngay lúc gắn muộn và gỡ đúng đăng ký; không chen listener tùy ý vào giữa commit hiện tại.

## 8. Harness xác định: kiểm tra quyền completion, không giả loader

### 8.1. GalleryPreviewModelTest.cpp

Theo [Write C++ Tests, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6), Simple Test được khai báo bằng macro; đặt tệp dưới `Private/Tests`. Test này không tạo Actor hoặc tải mesh. Input success/failure do harness chủ động truyền.

```cpp
#if WITH_DEV_AUTOMATION_TESTS
#include "Misc/AutomationTest.h"
#include "GalleryPreviewModel.h"

IMPLEMENT_SIMPLE_AUTOMATION_TEST(
    FGalleryPreviewTicketTest,
    "GalleryAsync.Model.CurrentTicketOnly",
    EAutomationTestFlags::EditorContext
        | EAutomationTestFlags::EngineFilter)

bool FGalleryPreviewTicketTest::RunTest(const FString& Parameters)
{
    FGalleryPreviewModel M;
    FName Error;
    int32 A = -1, B = -1, C = -1, D = -1;

    TestFalse(TEXT("Closed rejects"), M.BeginRequest(FName(TEXT("A")), A, Error));
    TestEqual(TEXT("Rejected ticket zero"), A, 0);
    TestTrue(TEXT("Closed error"), Error == FName(TEXT("CLOSED")));
    if (!TestTrue(TEXT("Open"), M.Open(Error))) { return false; }
    TestTrue(TEXT("Idle"), M.Read().Phase == EGalleryPreviewPhase::Idle);
    TestTrue(TEXT("Begin A"), M.BeginRequest(FName(TEXT("A")), A, Error));
    TestEqual(TEXT("Ticket A"), A, 1);
    TestTrue(TEXT("Begin B"), M.BeginRequest(FName(TEXT("B")), B, Error));
    TestEqual(TEXT("Ticket B"), B, 2);
    TestFalse(TEXT("Old success ignored"), M.Complete(A, true, NAME_None));
    TestTrue(TEXT("B still pending"), M.CanComplete(B));
    TestTrue(TEXT("B current choice"), M.Read().ChoiceId == FName(TEXT("B")));
    TestTrue(TEXT("B fails"), M.Complete(B, false, FName(TEXT("MESH_UNAVAILABLE"))));
    TestTrue(TEXT("Failed"), M.Read().Phase == EGalleryPreviewPhase::Failed);
    TestFalse(TEXT("Duplicate cannot rescue"), M.Complete(B, true, NAME_None));
    TestTrue(TEXT("Retry A"), M.BeginRequest(FName(TEXT("A")), C, Error));
    TestEqual(TEXT("Retry ticket"), C, 3);
    TestTrue(TEXT("Error cleared"), M.Read().Failure.IsNone());
    TestTrue(TEXT("Retry completes"), M.Complete(C, true, NAME_None));
    TestTrue(TEXT("Ready"), M.Read().Phase == EGalleryPreviewPhase::Ready);

    M.Close();
    TestEqual(TEXT("Closed ticket"), M.Read().Ticket, 0);
    TestFalse(TEXT("Closed rejects callback"), M.Complete(C, true, NAME_None));
    TestTrue(TEXT("Reopen"), M.Open(Error));
    TestTrue(TEXT("Begin after reopen"), M.BeginRequest(FName(TEXT("B")), D, Error));
    TestEqual(TEXT("No reuse"), D, 4);
    int32 InvalidOutput = 999;
    TestFalse(TEXT("Empty rejected"), M.BeginRequest(NAME_None, InvalidOutput, Error));
    TestEqual(TEXT("Empty output cleared"), InvalidOutput, 0);
    TestTrue(TEXT("D remains pending"), M.CanComplete(D));
    TestFalse(TEXT("Open while open rejected"), M.Open(Error));
    TestTrue(TEXT("D still pending"), M.CanComplete(D));
    TestTrue(TEXT("D succeeds"), M.Complete(D, true, NAME_None));
    TestFalse(TEXT("Late failure ignored"), M.Complete(D, false, FName(TEXT("LATE"))));
    M.Close();
    M.Close();
    TestTrue(TEXT("Close repeated"), M.Read().Phase == EGalleryPreviewPhase::Closed);
    return true;
}
#endif
```

Sau build, tìm đúng tên test và lưu từng assertion; thấy tên trong Automation chưa chứng minh đã chạy.

### 8.2. Giới hạn của phép thử

Model nhận A cũ sau B mới theo thứ tự xác định. Nó kiểm tra gate, không kiểm tra delegate, handle, thread, asset hay cook. Không nhận model PASS thay chứng cứ loader.

Một lần runtime bấm A→B mà A đã xong trước B chưa tạo ca callback cũ đến muộn. Sleep hoặc tăng kích thước asset không bảo đảm thứ tự ấy. Nếu không tạo được giao thoa, ghi **chưa đủ điều kiện**; giữ model test và baseline runtime thành hai loại chứng cứ riêng.

## 9. Ma trận nghiệm thu và phân loại lỗi

### 9.1. Baseline

Các ca độc lập dùng phiên mới, trừ nơi ghi tiếp nối. Không có caller thứ hai.

| Ca | Thao tác | Oracle |
| --- | --- | --- |
| I01 | Mở level đúng cấu hình | Idle/ticket0, display và handle rỗng |
| I02 | Gửi A lần đầu | true/ticket1; mốc sau return có Loading hoặc terminal cùng ticket, không suy Ready từ bool |
| I03 | A hoàn tất thành công | Ready/A/1, failure None, assigned/visible/retained=1, handleActive=0 |
| I04 | Sau I03 gửi B | ticket2, A bị dọn; Ready cuối thuộc B/2 |
| I05 | Sau I04 đọc P nhiều lần | Không cấp ticket hoặc tải lại |
| I06 | C đóng, O mở, gửi A | Closed→Idle, A ticket3, không tái dùng1 |
| I07 | UNKNOWN trong khi Ready | false/error, OutTicket0, nội dung hiện hành giữ nguyên |
| I08 | O khi đang mở | false/ALREADY_OPEN, không cancel |
| I09 | C hai lần | Closed/ticket0, display rỗng |
| I10 | Request khi Closed | false/CLOSED, không tạo handle |
| I11 | Widget gắn sau Ready | Lần Refresh đầu đọc đúng state, không gửi lại |
| I12 | Ngoài Standalone | Guard từ chối, không là kiểm thử networking |

I02 cho phép khác biệt ở mốc đọc ngay sau lời gọi, **không bỏ oracle cuối**: asset baseline hợp lệ phải tới Ready như I03. Nếu Failed, giữ lỗi để điều tra thay vì nhận “pha nào cũng đạt”.

### 9.2. Lỗi và giao thoa

| Ca | Điều kiện riêng | Kết luận cần giữ |
| --- | --- | --- |
| E01 | Thiếu B hoặc path A/B trùng | Open từ chối, Closed; chưa thử loader |
| E02 | Missing fixture bật, path cố định thật sự vắng, gửi MISSING | Failed, không mesh; ghi REQUEST_HANDLE_INVALID hoặc MESH_UNAVAILABLE thực nhận |
| E03 | Sau Failed gửi A hợp lệ | Ticket mới; lỗi cũ được bỏ khi nhận, Ready chỉ sau apply |
| E04 | A còn chờ rồi gửi B nếu tạo được | Chỉ B được công bố cuối; không đòi A callback phải xuất hiện |
| E05 | Đóng khi request thật còn chờ | Closed, không tự mở lại; cần trace chứng minh đang chờ |
| E06 | Sau E05 mở rồi gửi B | Ticket mới, kết quả trước đóng không có quyền |
| E07 | EndPlay khi còn chờ | Thu quyền/dọn phần riêng, không gọi qua Actor cũ |
| E08 | Editor đủ nhưng output thiếu asset | Ghi output/cook/error; chưa quy lỗi cho ticket model |
| E09 | Ready nhưng camera quay đi | Tách component/renderer, không tải lại để chữa camera |

Missing fixture không phá asset thật. Nếu path đã tồn tại, điều kiện E02 sai. Loader có thể từ chối handle hoặc hoàn tất với mesh rỗng; đừng ép hai nhánh thành một diagnostic. E04/E05 chưa tạo được giao thoa thì ghi chưa đủ điều kiện, không giả callback engine từ harness.

### 9.3. Phiếu chứng cứ chưa chạy

```json
{
  "caseId": "I03",
  "enginePatchBuild": null,
  "targetConfiguration": null,
  "netMode": "Standalone",
  "map": "L_GalleryAsyncPreview",
  "ticketObserved": null,
  "assetPathObserved": null,
  "expected": {
    "phase": "Ready", "choice": "A",
    "assigned": true, "retained": true,
    "visible": true, "handleActive": false
  },
  "evidence": {
    "build": "NOT RUN", "modelTest": "NOT RUN",
    "runtimeLoader": "NOT RUN", "component": "NOT RUN",
    "renderedImage": "NOT RUN", "packaged": "NOT RUN"
  }
}
```

Không chép expected vào observed. Build chưa đạt thì giữ runtime NOT RUN; packaged cần đúng output mới, không lấy ảnh Editor điền thay.

### 9.4. Cổng chứng cứ của đúng lượt thử

Hồ sơ phải gắn với năm tệp source, dependency hiện có, Blueprint quầy/controller, map, A/B và widget tùy chọn của cùng phiên. Ghi engine patch/build, target/configuration, NetMode, asset paths và identity quầy; lưu bool, ticket, error cùng snapshot ở từng mốc. Bảng này là kế hoạch **chưa chạy**, không lấy một ảnh Ready hoặc tên test trong Automation thay cho các cổng còn lại.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler nhận đủ năm tệp, macro/dependency đúng, binary đang chạy tương ứng source | NOT RUN |
| Setup và nhận lệnh | Một quầy cùng World, Choices A/B riêng, missing fixture tắt; bool/ticket/error I01–I02 | NOT RUN |
| Model xác định | Từng assertion của CurrentTicketOnly và input completion do harness truyền, không có mesh hay loader được giả nhận | NOT RUN |
| Loader và áp dụng | I03/I04 có ticket/choice hiện hành, failure và component/property/handle được đọc sau completion | NOT RUN |
| Thay thế và đóng | E04–E07 có trace chứng minh request thật còn chờ; nếu chưa tạo được thì ghi chưa đủ điều kiện | NOT RUN |
| Trình bày và UI | Snapshot Ready của đúng ticket, mesh/camera/scale/light; getter không tạo request và UI không tự retry | NOT RUN |
| Nội dung phân phối | Output packaged mới, cấu hình cook và hành vi với đúng asset trong output ấy | NOT RUN |

Build chưa đạt thì lưu lỗi đầu tiên, dừng các cổng runtime và không chạy binary cũ để nhận source mới. I02 chưa có lời gọi tới quầy thì chưa thử loader; E02 có asset tại đường dẫn được khai báo là vắng thì chưa có precondition lỗi. Harness model có thể chứng minh một completion cũ bị từ chối theo input đã viết, nhưng không chứng minh delegate cũ thật đã lọt qua cancel trong engine.

Khi một bước lệch, giữ state và diagnostic tại bước đầu lệch trước khi gửi lại. Gửi A thêm lần nữa tạo ticket khác, nên kết quả của lần thử lại không sửa bằng chứng của ticket cũ. Không dùng Sleep, tải đồng bộ, chỉnh expected hoặc xóa asset thật để biến một cổng chưa thử thành PASS.

## 10. Vì sao chọn thiết kế này?

| Quyết định | Lý do và đánh đổi |
| --- | --- |
| Ticket mới trước cleanup | Thu quyền completion cũ trước khi cancel; đổi lại request mới thất bại không phục hồi mesh cũ |
| Payload chụp soft reference | Kết quả đi với lựa chọn lúc gửi, không đọc cấu hình mới; payload vẫn không thay ticket hoặc nguồn giữ |
| Property/component trước release | Quyền giữ Ready rõ ràng; cleanup phải bỏ cả hai, không chỉ ẩn |
| Model tách loader | Thử stale/close/failure xác định; không cho phép lấy model PASS thay runtime |
| Retry chủ động | Một lần thử lại là ticket mới; không spam loader từ timer UI |

Mở rộng hai preview đồng thời cần state/handle theo ô, không nhân đôi một bool quanh handle chung. Muốn giữ ảnh A trong lúc B tải cần state phân biệt nội dung đang thấy với request đang chờ; bỏ ClearDisplay đơn thuần sẽ làm nhãn và hình không cùng hợp đồng.

### 10.1. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm đầu-cuối gồm source mục 4–6 và test mục 8, hai mesh do người học chuẩn bị, Blueprint/map/driver ở mục 7 cùng hồ sơ I/E. Source không tạo sẵn các asset hay binary. Baseline đi từ Idle qua A/1 Ready, đổi B/2 Ready, đọc nhiều lần không cấp ticket, rồi Close/Open và nhận A/3. Đầu ra cần thu là thứ tự bool/error cùng phase/ticket/choice và các cờ assigned/visible/retained/handleActive, không chỉ một mesh cuối màn.

Năm lựa chọn trong bảng bảo vệ các ranh giới khác nhau. Ticket mới thu quyền cũ nhưng không xác nhận tải; payload giữ input nhưng không giữ mesh sống; property/component giữ kết quả nhưng không chứng minh camera thấy hình. Model tách loader tạo phép thử xác định nhưng không thay tích hợp; retry chủ động giữ UI không spam nhưng chưa cung cấp timeout hoặc tự phục hồi. Thêm giữ ảnh cũ khi chờ, hai ô preview hoặc listener tái nhập cần hợp đồng và oracle mới, không chỉ đổi một cờ Loading.

**Từ chối trước và sau nhận:** UNKNOWN khi đang Ready bị chặn trước BeginRequest nên giữ kết quả cũ và trả OutTicket=0. Ngược lại, request B hợp lệ có thể cấp ticket rồi không tạo được handle: hàm vẫn trả true/OutError=None, model thành Failed và A đã bị dọn. Đây không phải rollback lỗi nửa chừng; caller phải đọc snapshot cùng ticket. Chỉ kiểm tra bool sẽ gộp hai nhánh khác trách nhiệm.

**Quyền của completion và kết thúc:** Ticket cũ bị từ chối trước MoveTemp để không lấy handle mới; completion hiện hành thiếu mesh hoặc component không nhận mesh chuyển Failed, dọn display và bỏ phần giữ của handle đã xong theo nhánh mã. Close thu quyền model trước cancel; Open không đưa bộ cấp ticket về 0. Nếu context đã mất trong callback, mã đóng model rồi dọn phần riêng, không giữ Loading như thể có thể tiếp tục ở World cũ. Trường hợp báo completion ngoài game thread chỉ ghi lỗi và return, không được coi là đường phục hồi cross-thread đã triển khai; fixture yêu cầu đường gọi game thread đúng hợp đồng.

Các nhánh trên được phân tích từ source, **chưa có chứng cứ runtime**. Cancel có thể làm callback cũ không xuất hiện, nên không đòi E04 phải in một dòng stale để nhận an toàn. Ngược lại, không thấy callback cũng chưa chứng minh ca đã có giao thoa. EndPlay không trao quyền cho caller đọc lại endpoint đã kết thúc, và cleanup của quầy không là cam kết shutdown mọi I/O hoặc giảm RAM toàn process ngay lập tức.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa trong ca này |
| --- | --- | --- |
| Gửi A xong UI ghi thành công ngay | Bool nhận request bị hiểu là kết quả tải | Theo dõi snapshot có cùng ticket; chỉ trình bày Ready sau commit |
| Callback chạy nhưng quầy trắng | Hoàn tất không bảo đảm resolve ra mesh dùng được | Kiểm tra CapturedMesh.Get và failure; không bỏ nhánh MESH_UNAVAILABLE |
| B hiện rồi A cũ ghi đè | Completion không kiểm tra ticket hoặc kiểm tra quá muộn | CanComplete trước khi lấy handle và trước mọi thay đổi component |
| A cũ làm B mất handle | MoveTemp ActiveHandle trước gate thế hệ | Đổi thứ tự; stale return không chạm field của request mới |
| Đóng rồi quầy tự mở lại | Closed chỉ là một cờ UI, model còn nhận completion | Model.Close trước cancel và cleanup; mở mới cấp ticket khác |
| Request mới nhận nhưng còn nhãn/mesh cũ | Không định nghĩa chính sách giữ kết quả trước | Thực hiện clear-then-load nhất quán hoặc thiết kế state khác rõ ràng |
| Loading mãi sau refactor stalled | Đã tạo handle nhưng quên StartStalledHandle | Lưu field rồi bắt đầu đúng handle; không đổi UI thành Ready theo timer |
| Loading bị “sửa” bằng WaitUntilComplete | Ép đường chờ thành chặn game thread | Giữ callback, điều tra request/state; không biến async thành synchronous |
| Ready rồi mất mesh ngoài ý muốn | Không chuyển sang nguồn giữ phù hợp trước release | Property/component giữ trước khi release, rà nguồn ghi khác |
| Close xong asset vẫn có trong bộ nhớ | Chỉ nhìn một chủ thể và suy thời điểm GC | Kiểm kê tham chiếu khác; chỉ kết luận quầy đã bỏ phần riêng |
| Editor được nhưng packaged lỗi | Asset/cook/output chưa được kiểm chứng | Ghi output mới, đường dẫn và cấu hình cook; chạy ca packaged riêng |
| Retry không dứt, log dày | UI timer tạo request mới mỗi lần refresh | Getter chỉ đọc; thử lại là thao tác có giới hạn do đặc tả |
| Type có vẻ đúng nhưng không thấy hình | Ready logic bị nhầm với vị trí/camera/render | Đọc component rồi kiểm tra camera, scale, lighting như cổng riêng |
| UNKNOWN làm nội dung hiện tại biến mất | Validation đặt sau cleanup | Resolve/validate trước Model.Begin và trước dọn request cũ |
| Hai quầy can thiệp nhau | Handle/model/static field bị dùng chung | Giữ field theo instance; không dùng static state cho quyền xem của từng quầy |
| Completion gọi từ worker thread tùy ý | Getter/const bị hiểu là threadsafe | Tôn trọng game-thread contract; không truy cập model/component/handle ngoài phạm vi |

## 12. Bài thực hành độc lập

### Bài 1. Hai request nhưng một quyền áp dụng

Một model mới đã Open. Begin A cấp ticket 1, Begin B cấp ticket 2. Harness lần lượt gửi:

1. Complete(1, true, None).
2. Complete(2, false, MESH_UNAVAILABLE).
3. Complete(2, true, None).

Ghi bool của từng completion, phase/ticket/choice/failure cuối cùng và giải thích vì sao bước 3 không “sửa” được bước 2. Không được kết luận asset thật đã thất bại từ chuỗi harness này.

### Bài 2. False trước nhận và Failed sau nhận

Quầy đang Ready A/ticket 5. Hai ca độc lập:

- Ca X: caller gửi UNKNOWN.
- Ca Y: caller gửi B hợp lệ; model cấp ticket 6, nhưng RequestAsyncLoad không trả handle hợp lệ.

Nêu bool, OutTicket, OutError, snapshot và việc giữ mesh A trong từng ca. Nêu một lỗi UI xảy ra nếu nó chỉ nhìn bool để bật một thông báo xanh/đỏ.

### Bài 3. Đóng rồi mở lại

Một model đã cấp tới ticket 7 và đang Loading. Close, Open rồi Begin A. Harness cố Complete(7, true, None), sau đó Complete(ticket mới, true, None). Tính ticket mới và state cuối.

Nếu một bản sửa đặt LastIssuedTicket=0 trong Close, hãy đưa ra chuỗi đơn giản có thể làm completion cũ trùng một ticket mới. Vì sao việc Actor vẫn hợp lệ không giải quyết vấn đề ấy?

### Bài 4. Quyền giữ và hình ảnh

Đồng nghiệp nói: “Close đã ẩn component nên mesh chắc chắn bị xóa khỏi RAM”. Chỉ ra ba điều chưa được chứng minh và những field cần đọc để nhận đúng phạm vi cleanup.

Không ép GC hoặc dereference pointer đã bỏ để thay bằng chứng.

### Bài 5. Hai báo cáo thử

Báo cáo A ghi model Automation PASS cho chuỗi current/stale/failure. Báo cáo B ghi runtime chọn A rồi B, final Ready B, nhưng không có bằng chứng A còn chờ khi gửi B.

Mỗi báo cáo chứng minh điều gì? Ca nào còn thiếu trước khi nói “đã kiểm thử callback cũ tới muộn trong engine”? Nếu không tạo được giao thoa với asset nhỏ, nên báo gì thay vì thêm Sleep?

### Bài 6. Mở rộng sang hai preview đồng thời

Yêu cầu mới cho phép mở hai ô A và B độc lập. Hãy nêu những nơi không thể giữ nguyên từ fixture một ô: ticket/model, ActiveHandle, component/property, Close và UI. Đề xuất một khóa nhận diện ô và một cấu trúc request state tối thiểu.

## 13. Câu hỏi tự kiểm tra

1. Soft reference khác None có bảo đảm asset sẽ có trong output packaged không?
2. RequestChoice trả true có thể đồng thời để snapshot Failed không? Khi nào?
3. Vì sao CapturedMesh không được lấy lại bằng đọc Choices trong callback?
4. Tại sao stale completion phải return trước MoveTemp ActiveHandle?
5. Loading của model có đồng nghĩa có một phần trăm tiến độ đĩa cụ thể không?
6. Tại sao Close không reset bộ cấp ticket?
7. CancelHandle có chứng minh mọi I/O liên quan và mọi nguồn giữ asset đã dừng không?
8. Getter const hoặc BlueprintPure có cho phép gọi từ thread bất kỳ không?
9. Model test dùng Complete(..., true, ...) có chứng minh mesh đã được tải không?
10. Khi Ready nhưng không thấy hình, nên kiểm tra những cổng nào trước khi gửi lại request?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.** Lần lượt false, true, false. Sau bước 1, B/2 vẫn Loading vì ticket 1 đã mất quyền. Bước 2 nhận failure cho đúng ticket và chuyển Failed/B/2/MESH_UNAVAILABLE. Bước 3 bị từ chối vì ticket chỉ được hoàn tất từ Loading, không từ Failed. Đây là kết quả của state machine với input giả định, không phải quan sát loader hay đĩa.

**Bài 2.** X trả false, OutTicket 0, OutError CHOICE_NOT_ALLOWED; state Ready/A/5 và mesh A giữ nguyên. Y trả true, OutTicket 6, OutError None; snapshot Failed/B/6/REQUEST_HANDLE_INVALID, mesh A đã bị dọn theo clear-then-load. UI chỉ dùng bool sẽ báo Y thành công dù bản xem trước chưa có, hoặc chỉ dùng ảnh còn lại sẽ hiểu nhầm X đã đổi lựa chọn.

**Bài 3.** Ticket mới là 8; completion 7 false, completion 8 true, cuối Ready/A/8. Nếu reset counter, một A cũ ticket 1, Close/Open rồi B mới ticket 1 có thể làm completion A cũ trùng số. Actor hợp lệ chỉ cho biết đích callback còn tồn tại; nó không nhận diện lượt xem nào còn quyền ghi.

**Bài 4.** Ẩn không chứng minh component đã bỏ mesh, LoadedMesh đã null, handle đã được cancel/release hay những chủ thể khác đã bỏ asset. Đọc Closed/ticket0, assigned=false, visible=false, retained=false và handleActive=false của đúng quầy. Dù các field đạt, chỉ kết luận phần quyền giữ do quầy quản lý đã được bỏ; không nhận thời điểm GC hoặc RAM toàn process đã giảm.

**Bài 5.** A chứng minh gate model cho chuỗi đã viết và assertion đã chạy trong môi trường ghi nhận. B chứng minh một lượt runtime kết thúc đúng B, chưa chứng minh old callback đã tới muộn hoặc cancel đã gặp một request đang chạy. Cần trace và điều kiện tích hợp phù hợp cho giao thoa ấy. Nếu chưa tạo được, ghi ca chưa đủ điều kiện, giữ model test và runtime baseline là hai nhóm chứng cứ riêng; Sleep không cấp quyền suy ra thứ tự.

**Bài 6.** Cần state theo khóa ô, ví dụ SlotId Left/Right; mỗi ô giữ model/ticket, handle, soft snapshot, property kết quả và component tương ứng. Completion mang cả SlotId và ticket, resolve đúng ô trước check. Close một ô không được hủy ô khác; Close tất cả phải thu quyền cả hai rồi dọn riêng. UI đọc snapshot của đúng ô, không một bIsLoading toàn quầy. Bộ cấp ticket có thể theo từng ô nếu khóa ô và đời ô được định nghĩa không tái sử dụng gây nhầm.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Đó là một lựa chọn/path; phải kiểm tra nội dung của đúng output và lần tải thực. Asset có trong Editor không thay packaged.
2. Có. Model đã cấp ticket nhưng không tạo được handle là ví dụ ngay trong RequestChoice; true nghĩa đã nhận, không là Ready.
3. Để callback gắn với đúng lựa chọn lúc request được tạo. Cấu hình đọc muộn có thể không còn là input của request ấy; tuy vậy payload vẫn phải qua gate ticket.
4. Vì field có thể đang giữ request mới. Lấy nó trước gate cho phép completion cũ tước handle của request hiện hành.
5. Không. Đó là state chờ của ứng dụng, không là phép đo byte hoặc thời gian hoàn tất.
6. Để completion trước lần đóng không trùng ticket của request mới trên cùng instance. Closed/ticket0 thu quyền hiện tại nhưng không xóa lịch sử cấp.
7. Không. Cancel liên quan tới request/handle ấy; các request khác, dependency, cache hoặc holder khác có thể còn liên quan.
8. Không. Fixture đọc model và UObject trong game-thread contract; const và BlueprintPure không thay đồng bộ thread.
9. Không. Test truyền bSuccess như dữ kiện và không tạo mesh, request, component hay ảnh render.
10. Chốt ticket/Ready, failure, component assigned/visible/retained rồi camera/transform/scale/light/render. Không dùng request lặp để chữa một camera nhìn sai chỗ.

</details>

## 15. Checklist nghiệm thu và giới hạn bàn giao

- [ ] Xác nhận đúng năm tệp, macro module, dependency và generated include trước khi thử runtime.
- [ ] Chuẩn bị hai asset A/B riêng, chọn bằng picker và không gán mesh sẵn vào component baseline.
- [ ] Đọc rõ true/false của RequestChoice cùng ticket/error, không xem bool là kết quả tải.
- [ ] Chỉ nhận completion ở Loading với ticket hiện hành trước mọi thao tác lấy handle.
- [ ] Đối chiếu clear-then-load: request mới hợp lệ bỏ nội dung cũ, request bị từ chối trước nhận không dọn nội dung.
- [ ] Giữ property/component trước release handle; khi đóng dọn cả component, property và handle của quầy.
- [ ] Kiểm tra Close/Open không tái sử dụng ticket và không tự mở lại từ completion cũ.
- [ ] Ghi model harness, loader runtime, component readback, hình ảnh và packaged thành các cổng riêng.
- [ ] Để NOT RUN hoặc chưa đủ điều kiện cho ca chưa có chứng cứ, không chép expected sang observed.
- [ ] Giữ thử lỗi MISSING ở Blueprint riêng, chỉ dùng path cố định đã xác nhận vắng, không phá asset thật.
- [ ] Giữ UI chỉ đọc và gỡ đúng timer của nó; không retry theo nhịp refresh.
- [ ] Tôn trọng game-thread/Standalone/lifecycle của fixture; không suy đã hỗ trợ multiplayer hoặc module hot-unload.
- [ ] Khi oracle lệch, lưu bước đầu lệch và môi trường; không đổi oracle hoặc chèn tải đồng bộ để che lỗi.
- [ ] Chỉ kết luận phần quầy đã dọn, không tuyên bố asset toàn engine đã bị thu hồi tức thì.

Bộ bàn giao của bài gồm source, cấu hình asset/map/driver và phiếu từng ca. Chưa có một cổng build/runtime nào được biên soạn thay bằng chứng chạy thật. Trọng tâm mang theo là quyền của kết quả: **đã tải xong**, **được phép áp dụng** và **đã được giao diện quan sát** là ba mốc khác nhau.

## 16. Tài liệu tham khảo chính thức

Các nguồn Epic tra hợp đồng, không chứng nhận GalleryAsyncLab đã chạy. Đối chiếu header engine thực; nhãn phân biệt API 5.5 với hướng dẫn 5.6.

1. [Asynchronous Asset Loading — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asynchronous-asset-loading-in-unreal-engine?application_version=5.6): resolve và kết quả tải.
2. [Object Pointers — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): soft và property mạnh.
3. [FStreamableManager::RequestAsyncLoad — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FStreamableManager/RequestAsyncLoad?application_version=5.5): tham số handle/stalled.
4. [FStreamableHandle — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle?application_version=5.5): cancel/release/start stalled.
5. [UAssetManager — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager?application_version=5.5): accessor manager.
6. [UStaticMeshComponent — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UStaticMeshComponent?application_version=5.5): gán/đọc mesh.
7. [Write C++ Tests — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/write-cplusplus-tests-in-unreal-engine?application_version=5.6): Simple Automation Test.
