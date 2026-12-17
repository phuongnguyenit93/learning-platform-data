# GameInstance và dữ liệu cần giữ khi chuyển màn

> **Trọng tâm bài học:** Đổi màn không nhất thiết kết thúc một lượt tham quan, nhưng các Actor thuộc màn cũ không phải là hành lý để mang sang màn mới. **Nguyên tắc cốt lõi:** Giữ trạng thái bằng giá trị trong GameInstance, tạo lại đối tượng trình bày ở màn đích và chỉ xác nhận chuyển màn khi đúng nơi nhận đã bắt đầu hoạt động.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lifetime GameInstance, World, lượt nghiệp vụ và dữ liệu trên thiết bị.
2. Chọn dữ liệu bằng giá trị để đi qua một lần chuyển màn, thay vì giữ Actor, Widget hoặc component của màn trước.
3. Tạo một GameInstance C++ tùy chỉnh, đăng ký nó trong project và truy cập từ Actor đang thuộc World hợp lệ.
4. Tách việc chấp nhận yêu cầu chuyển màn khỏi việc xác nhận đã tới màn đích.
5. Thiết kế reset có chủ đích để lượt mới không nhận nhầm dữ liệu của lượt trước.
6. Lập biên bản kiểm chứng có dữ kiện cố định mà không coi mã nguồn hay cột kỳ vọng là bằng chứng runtime.

Bài thuộc chương **Gameplay Framework**, module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Ví dụ là một triển lãm ảo đơn người chơi có hai phòng. Không có giao dịch, tài khoản thật hoặc dịch vụ ngoài trong ca mẫu.

## 1. Bốn vòng đời, không phải một biến “global”

Epic mô tả GameInstance là đối tượng quản lý của một instance trò chơi đang chạy. PIE tạo GameInstance riêng cho từng PIE instance, không phải một đối tượng dùng chung mọi cửa sổ thử. [UGameInstance — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UGameInstance?application_version=5.5)

Trong triển lãm hai phòng, đổi Lobby sang Color là đổi môi trường trình bày, không phải yêu cầu mất các dấu đã nhận. Quyết định của bài là **GameInstance giữ sổ lượt; mỗi map tạo người đọc sổ mới.** Sổ không giữ ngược về người đọc.

| Vòng đời / định danh | Ý nghĩa trong fixture |
| --- | --- |
| InstanceId | Một GameInstance của phiên ứng dụng; qua hai map vẫn cùng mã |
| RunId | Một lượt tham quan; kết thúc A rồi mở B phải có mã khác |
| ActorMarker | Một driver thuộc map; dùng chẩn đoán, không làm mã lượt |
| TransferTicket | Một ý định chuyển cụ thể; không là bằng chứng đã tới nơi |

Lượt nghiệp vụ ngắn hơn lifetime GameInstance. Nếu không reset có chủ đích, mở B trong cùng ứng dụng dễ nhận dữ liệu A. Ngược lại, giữ RAM qua map không tự giữ dữ liệu sau khi đóng ứng dụng. Hệ SaveGame cần mô hình và thao tác ghi/đọc riêng; fixture không gọi hàm SaveGame nào. [Saving and Loading Your Game — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6)

GameInstance cũng không tự replicate giữa server và client. Ví dụ này từ chối World không standalone; không được bỏ check rồi coi nó là trạng thái chung của mạng. [Gameplay Framework — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-framework-in-unreal-engine?application_version=5.6)

## 2. Chọn hành lý theo nhu cầu màn đích

| Dữ liệu cần qua map | Biểu diễn trong sổ | Không mang theo |
| --- | --- | --- |
| Mã lượt, nhãn giả định | FGuid, FString giới hạn | Actor được dùng như ID |
| Lựa chọn lời dẫn | bool | AudioComponent của Lobby |
| Các dấu đã nhận | TArray<FName> có whitelist | Actor hiện vật hoặc mesh |
| Phòng đã xác nhận | Enum | UWorld của phòng cũ |
| Ý định chuyển | From/To, ticket, RunId | Callback giữ level cũ |
| Thông tin hiển thị | Snapshot giá trị | Widget/binding của Lobby |

Một mã không tự tìm ra Actor. Map mới phải diễn giải ID qua catalog của nó, không cast chuỗi thành địa chỉ hoặc lấy Actor đầu tiên tìm được.

Ba ID cố định của fixture:

| Mã | Phòng được phép cấp |
| --- | --- |
| Panel_Intro | Lobby |
| Panel_Hue | Color |
| Panel_Light | Color |

Nhận lại dấu đã có là yêu cầu hợp lệ nhưng không thêm phần tử. Nhận sai phòng hoặc ID lạ là lỗi đầu vào, không sửa sổ.

Getter trả struct bằng giá trị: caller không sửa trực tiếp mảng và không giữ đối tượng map cũ. Đổi lại, snapshot không tự cập nhật. UI phải đọc lại sau thao tác; không dùng một count cache làm nguồn sự thật.

## 3. Đặc tả hai map và trạng thái chuyển

### 3.1. Dữ kiện cố định

Dùng project C++ tên **GalleryCarry** và hai map đã lưu:

- `/Game/Maps/L_VisitLobby`, tên ngắn `L_VisitLobby`.
- `/Game/Maps/L_VisitColor`, tên ngắn `L_VisitColor`.

Các tên ngắn này phải duy nhất trong fixture. Driver dùng tên map hiện tại để đối chiếu cấu hình của mình, không dùng phương pháp tìm map tổng quát cho một project có nhiều map trùng tên.

Đầu vào baseline:

- Nhãn: `Khach-A`.
- Lời dẫn: bật.
- Lobby nhận `Panel_Intro`.
- Sang Color nhận `Panel_Hue` rồi `Panel_Light`.
- Quay lại Lobby, sau đó kết thúc lượt.
- Mở lượt mới `Khach-B` với lời dẫn tắt.

Oracle cuối lượt A là ba dấu; oracle đầu lượt B là không có dấu nào. InstanceId phải không đổi qua hai lần chuyển trong cùng GameInstance; RunId phải đổi sau khi kết thúc A và tạo B.

### 3.2. Ba trạng thái ứng dụng

Không cần thêm một enum Loading giả nếu không có bằng chứng về tiến độ engine. Sổ của bài chỉ có:

1. **Không có lượt:** chưa được đánh dấu hoặc chuyển theo luồng fixture.
2. **Có lượt, không pending:** cho phép đánh dấu hoặc yêu cầu chuyển.
3. **Có lượt, có pending:** khóa sửa dấu và khóa yêu cầu chuyển mới cho tới xác nhận hoặc hành động phục hồi tường minh.

Pending nghĩa là **sổ đã chấp nhận một ý định chưa được phía nhận xác nhận**. Trong luồng driver, record được ghi trước lời gọi OpenLevel; trong harness native không gọi OpenLevel, pending chỉ là trạng thái logic. Nó không cho biết phần trăm tải, không chứng minh yêu cầu đã được engine xử lý thành công và không được dùng thay tín hiệu đến nơi.

### 3.3. Yêu cầu và xác nhận là hai sự kiện

Driver màn nguồn gọi `TryBeginTransfer`, nhận ticket rồi gọi `OpenLevel`. Hàm OpenLevel được API công bố trả `void`; không được biến việc lời gọi trả về thành kết quả “đã tới màn đích”. Nó có world context, tên level và các tùy chọn URL. Bài dùng đích cố định và `bAbsolute=true`, không mang chuỗi options tự do từ UI. [UGameplayStatics::OpenLevel — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/OpenLevel?application_version=5.5)

Khi Actor của map đích bắt đầu, nó đối chiếu map thực và gọi `TryObserveArrival`. Chỉ nhánh pending đúng RunId, From/To hợp lệ và To khớp map hiện tại mới cập nhật LastConfirmedStop.

Actor màn nguồn không tự ghi “Color đã đến” trước khi chuyển. Nếu map đích thiếu driver, pending còn nguyên để thể hiện chưa có xác nhận của ứng dụng.

### 3.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Lobby mới, chưa có lượt"] --> B["Mở lượt và tạo RunId"]
    B --> C["Ghi dấu hợp lệ vào sổ giá trị"]
    C --> D["Kiểm tra World và tên map thực"]
    D --> E["Ghi pending ticket tới Color"]
    E --> F["Gửi OpenLevel, chưa công bố đến nơi"]
    F --> G["Actor Color mới BeginPlay"]
    G --> H{"Đúng GameInstance và map"}
    H -->|Không| I["Từ chối, giữ nguyên sổ"]
    H -->|Có| J{"Pending thuộc lượt và đích hiện tại"}
    J -->|Có| K["Xác nhận Color, xóa pending"]
    J -->|Không| L["Báo thiếu hoặc sai hợp đồng"]
    K --> M["UI mới đọc snapshot giá trị"]
    M --> N["Quay Lobby bằng một ticket mới"]
    N --> O["Kết thúc lượt khi không pending"]
    O --> P["Mở lượt B, mảng dấu rỗng"]
```

Biểu đồ chỉ mô tả điều kiện nhận của ứng dụng. Nó không biểu diễn các callback nội bộ LoadMap, thứ tự khởi tạo mọi Actor hoặc một cơ chế đo tiến độ tải.

## 4. Chuẩn bị và giới hạn chứng minh

Bài nhắm quy trình C++ UE 5.6. Các API cụ thể được ghim 5.5 khi đó là nhánh tài liệu đã đối chiếu; cần rà header engine cài đặt trước khi tích hợp nhánh khác.

**Chưa build, chạy PIE/standalone hoặc đóng gói bộ mã trong một phiên Unreal thực tế.** Bảng và log là kỳ vọng, không phải kết quả quan sát.

Phạm vi: một người chơi local standalone, hai full map thay nhau, thao tác đồng bộ game thread, một driver mỗi map. Không streaming, timer/async/delegate riêng trong GameInstance, không ghi đĩa hay gọi dịch vụ. Không reset sổ từ Actor.EndPlay hoặc tự sửa dữ liệu khi tới map ngoài hợp đồng.

Tạo bốn tệp trong module game hiện có:

```text
Source/GalleryCarry/
  Public/GalleryVisitGameInstance.h
  Public/GalleryMapDriver.h
  Private/GalleryVisitGameInstance.cpp
  Private/GalleryMapDriver.cpp
```

Dependency thông thường: Core, CoreUObject, Engine. Macro export GALLERYCARRY_API phải đổi đúng module nếu tên khác; generated header khớp file. Hai map và graph điều khiển cần tạo trong editor; mã không tự sinh asset.

## 5. Sản phẩm mẫu: GameInstance giữ sổ giá trị qua hai map

### 5.1. GalleryVisitGameInstance.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/GameInstance.h"
#include "GalleryVisitGameInstance.generated.h"

UENUM(BlueprintType)
enum class EGalleryStop : uint8
{
    Lobby,
    Color
};

USTRUCT(BlueprintType)
struct FGalleryVisitSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    bool bActive = false;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    FGuid RunId;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    FString VisitorLabel;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    bool bGuideAudio = false;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    TArray<FName> StampIds;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    EGalleryStop LastConfirmedStop = EGalleryStop::Lobby;
};

UCLASS()
class GALLERYCARRY_API UGalleryVisitGameInstance : public UGameInstance
{
    GENERATED_BODY()

public:
    virtual void Init() override;
    virtual void Shutdown() override;

    UFUNCTION(BlueprintPure, Category = "Visit")
    FGalleryVisitSnapshot ReadVisit() const;

    UFUNCTION(BlueprintPure, Category = "Visit")
    bool HasPendingTransfer() const;

    UFUNCTION(BlueprintPure, Category = "Visit")
    FString DescribeVisit() const;

    bool TryBeginVisit(
        const FString& InLabel,
        bool bInGuideAudio,
        FString& OutError);

    bool TryAddStamp(
        EGalleryStop Source,
        FName StampId,
        bool& bOutAdded,
        FString& OutError);

    bool TryBeginTransfer(
        EGalleryStop Source,
        EGalleryStop Target,
        FGuid& OutTicket,
        FString& OutError);

    bool TryObserveArrival(
        EGalleryStop ArrivedStop,
        bool& bOutNewConfirmation,
        FString& OutError);

    bool TryAbandonPendingRecord(
        EGalleryStop CurrentStop,
        const FGuid& ExpectedTicket,
        FString& OutError);

    bool TryEndVisit(FString& OutError);

    FGuid ReadPendingTicket() const;
    FGuid ReadInstanceId() const { return InstanceId; }

    static bool IsKnownStop(EGalleryStop Stop);
    static FName MapShortName(EGalleryStop Stop);
    static FName MapPackageName(EGalleryStop Stop);

private:
    void ClearPendingRecord();
    void ClearVisit();

    UPROPERTY(Transient)
    FGuid InstanceId;

    UPROPERTY(Transient)
    FGalleryVisitSnapshot Visit;

    UPROPERTY(Transient)
    bool bPending = false;

    UPROPERTY(Transient)
    FGuid PendingTicket;

    UPROPERTY(Transient)
    FGuid PendingRunId;

    UPROPERTY(Transient)
    EGalleryStop PendingFrom = EGalleryStop::Lobby;

    UPROPERTY(Transient)
    EGalleryStop PendingTo = EGalleryStop::Lobby;
};
```

Trong struct không có UObject pointer. Các property BlueprintReadOnly phục vụ đọc snapshot; phương thức thay đổi native không được đưa trực tiếp ra graph. Mọi lệnh từ graph trong fixture đi qua driver để kiểm tra World/map.

`Transient` thể hiện ý định không lưu các trường runtime qua serialization thông thường; nó không thay một hệ SaveGame và không phải quy tắc reset nghiệp vụ. Chính các hàm bên dưới quyết định lúc nào sổ rỗng.

### 5.2. GalleryVisitGameInstance.cpp

```cpp
#include "GalleryVisitGameInstance.h"

void UGalleryVisitGameInstance::Init()
{
    Super::Init();
    InstanceId = FGuid::NewGuid();
    ClearVisit();
}

void UGalleryVisitGameInstance::Shutdown()
{
    ClearVisit();
    InstanceId = FGuid();
    Super::Shutdown();
}

FGalleryVisitSnapshot UGalleryVisitGameInstance::ReadVisit() const
{
    return Visit;
}

bool UGalleryVisitGameInstance::HasPendingTransfer() const
{
    return bPending;
}

FGuid UGalleryVisitGameInstance::ReadPendingTicket() const
{
    return bPending ? PendingTicket : FGuid();
}

bool UGalleryVisitGameInstance::IsKnownStop(EGalleryStop Stop)
{
    return Stop == EGalleryStop::Lobby || Stop == EGalleryStop::Color;
}

FName UGalleryVisitGameInstance::MapShortName(EGalleryStop Stop)
{
    switch (Stop)
    {
    case EGalleryStop::Lobby:
        return FName(TEXT("L_VisitLobby"));
    case EGalleryStop::Color:
        return FName(TEXT("L_VisitColor"));
    default:
        return NAME_None;
    }
}

FName UGalleryVisitGameInstance::MapPackageName(EGalleryStop Stop)
{
    switch (Stop)
    {
    case EGalleryStop::Lobby:
        return FName(TEXT("/Game/Maps/L_VisitLobby"));
    case EGalleryStop::Color:
        return FName(TEXT("/Game/Maps/L_VisitColor"));
    default:
        return NAME_None;
    }
}

void UGalleryVisitGameInstance::ClearPendingRecord()
{
    bPending = false;
    PendingTicket = FGuid();
    PendingRunId = FGuid();
    PendingFrom = EGalleryStop::Lobby;
    PendingTo = EGalleryStop::Lobby;
}

void UGalleryVisitGameInstance::ClearVisit()
{
    ClearPendingRecord();
    Visit = FGalleryVisitSnapshot();
}

bool UGalleryVisitGameInstance::TryBeginVisit(
    const FString& InLabel,
    bool bInGuideAudio,
    FString& OutError)
{
    OutError.Reset();

    if (Visit.bActive || bPending)
    {
        OutError = TEXT("VISIT_ALREADY_ACTIVE");
        return false;
    }

    const FString CleanLabel = InLabel.TrimStartAndEnd();
    if (CleanLabel.IsEmpty() || CleanLabel.Len() > 32)
    {
        OutError = TEXT("LABEL_LENGTH_OUTSIDE_1_32");
        return false;
    }

    FGalleryVisitSnapshot NewVisit;
    NewVisit.bActive = true;
    NewVisit.RunId = FGuid::NewGuid();
    NewVisit.VisitorLabel = CleanLabel;
    NewVisit.bGuideAudio = bInGuideAudio;
    NewVisit.LastConfirmedStop = EGalleryStop::Lobby;

    Visit = MoveTemp(NewVisit);
    ClearPendingRecord();
    return true;
}

bool UGalleryVisitGameInstance::TryAddStamp(
    EGalleryStop Source,
    FName StampId,
    bool& bOutAdded,
    FString& OutError)
{
    bOutAdded = false;
    OutError.Reset();

    if (!Visit.bActive)
    {
        OutError = TEXT("NO_ACTIVE_VISIT");
        return false;
    }
    if (bPending)
    {
        OutError = TEXT("TRANSFER_RECORD_PENDING");
        return false;
    }
    if (!IsKnownStop(Source) || Visit.LastConfirmedStop != Source)
    {
        OutError = TEXT("SOURCE_NOT_CONFIRMED");
        return false;
    }

    const bool bAllowed =
        (Source == EGalleryStop::Lobby
            && StampId == FName(TEXT("Panel_Intro")))
        || (Source == EGalleryStop::Color
            && (StampId == FName(TEXT("Panel_Hue"))
                || StampId == FName(TEXT("Panel_Light"))));

    if (!bAllowed)
    {
        OutError = TEXT("STAMP_NOT_ALLOWED_AT_SOURCE");
        return false;
    }

    if (Visit.StampIds.Contains(StampId))
    {
        return true;
    }
    if (Visit.StampIds.Num() >= 3)
    {
        OutError = TEXT("STAMP_LIMIT_REACHED");
        return false;
    }

    Visit.StampIds.Add(StampId);
    bOutAdded = true;
    return true;
}

bool UGalleryVisitGameInstance::TryBeginTransfer(
    EGalleryStop Source,
    EGalleryStop Target,
    FGuid& OutTicket,
    FString& OutError)
{
    OutTicket = FGuid();
    OutError.Reset();

    if (!Visit.bActive)
    {
        OutError = TEXT("NO_ACTIVE_VISIT");
        return false;
    }
    if (bPending)
    {
        OutError = TEXT("TRANSFER_RECORD_PENDING");
        return false;
    }
    if (!IsKnownStop(Source) || !IsKnownStop(Target)
        || Source == Target || Visit.LastConfirmedStop != Source)
    {
        OutError = TEXT("INVALID_TRANSFER_ROUTE");
        return false;
    }

    bPending = true;
    PendingTicket = FGuid::NewGuid();
    PendingRunId = Visit.RunId;
    PendingFrom = Source;
    PendingTo = Target;
    OutTicket = PendingTicket;
    return true;
}

bool UGalleryVisitGameInstance::TryObserveArrival(
    EGalleryStop ArrivedStop,
    bool& bOutNewConfirmation,
    FString& OutError)
{
    bOutNewConfirmation = false;
    OutError.Reset();

    if (!Visit.bActive)
    {
        OutError = TEXT("NO_ACTIVE_VISIT");
        return false;
    }
    if (!IsKnownStop(ArrivedStop))
    {
        OutError = TEXT("UNKNOWN_ARRIVAL_STOP");
        return false;
    }

    if (!bPending)
    {
        if (Visit.LastConfirmedStop == ArrivedStop)
        {
            return true;
        }
        OutError = TEXT("ARRIVAL_WITHOUT_EXPECTED_TRANSFER");
        return false;
    }

    if (!PendingTicket.IsValid()
        || PendingRunId != Visit.RunId
        || PendingFrom != Visit.LastConfirmedStop
        || PendingTo != ArrivedStop)
    {
        OutError = TEXT("ARRIVAL_DOES_NOT_MATCH_RECORD");
        return false;
    }

    Visit.LastConfirmedStop = ArrivedStop;
    ClearPendingRecord();
    bOutNewConfirmation = true;
    return true;
}

bool UGalleryVisitGameInstance::TryAbandonPendingRecord(
    EGalleryStop CurrentStop,
    const FGuid& ExpectedTicket,
    FString& OutError)
{
    OutError.Reset();

    if (!Visit.bActive || !bPending)
    {
        OutError = TEXT("NO_PENDING_RECORD");
        return false;
    }
    if (!ExpectedTicket.IsValid()
        || ExpectedTicket != PendingTicket
        || PendingRunId != Visit.RunId
        || PendingFrom != CurrentStop
        || Visit.LastConfirmedStop != CurrentStop)
    {
        OutError = TEXT("CANNOT_ABANDON_THIS_RECORD");
        return false;
    }

    ClearPendingRecord();
    return true;
}

bool UGalleryVisitGameInstance::TryEndVisit(FString& OutError)
{
    OutError.Reset();

    if (bPending)
    {
        OutError = TEXT("TRANSFER_RECORD_PENDING");
        return false;
    }
    if (!Visit.bActive)
    {
        OutError = TEXT("NO_ACTIVE_VISIT");
        return false;
    }

    ClearVisit();
    return true;
}

FString UGalleryVisitGameInstance::DescribeVisit() const
{
    return FString::Printf(
        TEXT("Instance=%s Active=%d Run=%s Label=%s Audio=%d "
             "Stamps=%d Stop=%s Pending=%d Ticket=%s"),
        *InstanceId.ToString(),
        Visit.bActive ? 1 : 0,
        *Visit.RunId.ToString(),
        *Visit.VisitorLabel,
        Visit.bGuideAudio ? 1 : 0,
        Visit.StampIds.Num(),
        *MapShortName(Visit.LastConfirmedStop).ToString(),
        bPending ? 1 : 0,
        *ReadPendingTicket().ToString());
}
```

### 5.3. Đọc hợp đồng của sổ

- Không giữ Actor/Widget/World; chỉ ID và giá trị. Map mới tự dựng cách trình bày.
- Getter không reset. Duplicate trả true/Added=false; caller không tự phát thưởng hay tăng count riêng.
- BeginTransfer chỉ ghi ý định, không đổi LastConfirmedStop. Đích phải xác nhận sau context check.
- Ticket phân biệt record của fixture, không chứng thực người dùng hoặc tạo quyền mạng.
- AbandonPendingRecord chỉ xóa ý định ứng dụng, không hủy OpenLevel. Nếu travel vẫn hoàn tất, đích phải từ chối record đã bị bỏ.

Các hàm native là API nội bộ của fixture; kiểm tra World/map nằm ở driver. Đây không là ranh giới bảo mật cho mã C++ tùy ý.

## 6. Driver: người đọc mới thuộc map mới

### 6.1. GalleryMapDriver.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryVisitGameInstance.h"
#include "GalleryMapDriver.generated.h"

UCLASS()
class GALLERYCARRY_API AGalleryMapDriver : public AActor
{
    GENERATED_BODY()

public:
    AGalleryMapDriver();

    UPROPERTY(EditInstanceOnly, Category = "Visit")
    EGalleryStop ConfiguredStop = EGalleryStop::Lobby;

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool StartDemoVisit(const FString& Label, bool bGuideAudio);

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool MarkCurrentPanel(FName StampId);

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool TravelToOtherGallery();

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool AbandonPendingRecordIfStillHere();

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool EndDemoVisit();

    UFUNCTION(BlueprintPure, Category = "Visit")
    FString GetStateText() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
    UGalleryVisitGameInstance* ResolveContext(FString& OutError) const;
    void ReportResult(const TCHAR* Operation, bool bOk, const FString& Error) const;

    bool bEndingPlay = false;
    FGuid ActorMarker;
};
```

### 6.2. GalleryMapDriver.cpp

```cpp
#include "GalleryMapDriver.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"

AGalleryMapDriver::AGalleryMapDriver()
{
    PrimaryActorTick.bCanEverTick = false;
    RootComponent =
        CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
}

UGalleryVisitGameInstance* AGalleryMapDriver::ResolveContext(
    FString& OutError) const
{
    OutError.Reset();

    if (bEndingPlay)
    {
        OutError = TEXT("DRIVER_ENDING_PLAY");
        return nullptr;
    }

    UWorld* World = GetWorld();
    if (!World || !World->IsGameWorld())
    {
        OutError = TEXT("NO_GAME_WORLD");
        return nullptr;
    }
    if (World->GetNetMode() != NM_Standalone)
    {
        OutError = TEXT("STANDALONE_FIXTURE_ONLY");
        return nullptr;
    }

    const FName Expected =
        UGalleryVisitGameInstance::MapShortName(ConfiguredStop);
    const FName Actual(
        *UGameplayStatics::GetCurrentLevelName(this, true));

    if (Expected.IsNone() || Actual != Expected)
    {
        OutError = TEXT("DRIVER_STOP_DOES_NOT_MATCH_MAP");
        return nullptr;
    }

    UGalleryVisitGameInstance* State =
        Cast<UGalleryVisitGameInstance>(GetGameInstance());
    if (!State)
    {
        OutError = TEXT("CUSTOM_GAME_INSTANCE_NOT_CONFIGURED");
        return nullptr;
    }

    return State;
}

void AGalleryMapDriver::ReportResult(
    const TCHAR* Operation,
    bool bOk,
    const FString& Error) const
{
    UE_LOG(
        LogTemp,
        Display,
        TEXT("[GalleryCarry] Actor=%s Op=%s Ok=%d Detail=%s"),
        *ActorMarker.ToString(),
        Operation,
        bOk ? 1 : 0,
        *Error);
}

void AGalleryMapDriver::BeginPlay()
{
    Super::BeginPlay();
    ActorMarker = FGuid::NewGuid();
    bEndingPlay = false;

    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("BeginPlayContext"), false, Error);
        return;
    }

    const FGalleryVisitSnapshot Before = State->ReadVisit();
    if (!Before.bActive)
    {
        UE_LOG(
            LogTemp,
            Display,
            TEXT("[GalleryCarry] Actor=%s No active visit; %s"),
            *ActorMarker.ToString(),
            *State->DescribeVisit());
        return;
    }

    bool bNewConfirmation = false;
    const bool bOk = State->TryObserveArrival(
        ConfiguredStop, bNewConfirmation, Error);
    ReportResult(TEXT("ObserveArrival"), bOk, Error);

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[GalleryCarry] NewConfirmation=%d %s"),
        bNewConfirmation ? 1 : 0,
        *State->DescribeVisit());
}

bool AGalleryMapDriver::StartDemoVisit(
    const FString& Label,
    bool bGuideAudio)
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("Start"), false, Error);
        return false;
    }
    if (ConfiguredStop != EGalleryStop::Lobby)
    {
        ReportResult(TEXT("Start"), false, TEXT("START_ONLY_IN_LOBBY"));
        return false;
    }

    const bool bOk = State->TryBeginVisit(Label, bGuideAudio, Error);
    ReportResult(TEXT("Start"), bOk, Error);
    return bOk;
}

bool AGalleryMapDriver::MarkCurrentPanel(FName StampId)
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("Mark"), false, Error);
        return false;
    }

    bool bAdded = false;
    const bool bOk =
        State->TryAddStamp(ConfiguredStop, StampId, bAdded, Error);
    ReportResult(TEXT("Mark"), bOk, Error);
    UE_LOG(LogTemp, Display, TEXT("[GalleryCarry] Added=%d"), bAdded ? 1 : 0);
    return bOk;
}

bool AGalleryMapDriver::TravelToOtherGallery()
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("Travel"), false, Error);
        return false;
    }

    const EGalleryStop Target =
        ConfiguredStop == EGalleryStop::Lobby
        ? EGalleryStop::Color
        : EGalleryStop::Lobby;

    const FName Destination =
        UGalleryVisitGameInstance::MapPackageName(Target);
    if (Destination.IsNone())
    {
        ReportResult(TEXT("Travel"), false, TEXT("NO_DESTINATION_PACKAGE"));
        return false;
    }

    FGuid Ticket;
    if (!State->TryBeginTransfer(
            ConfiguredStop, Target, Ticket, Error))
    {
        ReportResult(TEXT("Travel"), false, Error);
        return false;
    }

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[GalleryCarry] Request only: Ticket=%s Target=%s"),
        *Ticket.ToString(),
        *Destination.ToString());

    // No success result for destination loading is inferred here.
    UGameplayStatics::OpenLevel(this, Destination, true, FString());
    return true;
}

bool AGalleryMapDriver::AbandonPendingRecordIfStillHere()
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("AbandonRecord"), false, Error);
        return false;
    }

    const FGuid Ticket = State->ReadPendingTicket();
    const bool bOk = State->TryAbandonPendingRecord(
        ConfiguredStop, Ticket, Error);
    ReportResult(TEXT("AbandonRecord"), bOk, Error);
    return bOk;
}

bool AGalleryMapDriver::EndDemoVisit()
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    if (!State)
    {
        ReportResult(TEXT("End"), false, Error);
        return false;
    }

    const bool bOk = State->TryEndVisit(Error);
    ReportResult(TEXT("End"), bOk, Error);
    return bOk;
}

FString AGalleryMapDriver::GetStateText() const
{
    FString Error;
    UGalleryVisitGameInstance* State = ResolveContext(Error);
    return State ? State->DescribeVisit() : Error;
}

void AGalleryMapDriver::EndPlay(const EEndPlayReason::Type Reason)
{
    bEndingPlay = true;
    UE_LOG(
        LogTemp,
        Display,
        TEXT("[GalleryCarry] Driver leaving map: Actor=%s Reason=%d"),
        *ActorMarker.ToString(),
        static_cast<int32>(Reason));

    // Intentionally do not clear the visit stored by GameInstance.
    Super::EndPlay(Reason);
}
```

### 6.3. Context đúng và cleanup đúng chủ

GetCurrentLevelName có tùy chọn bỏ prefix editor/streaming; fixture dùng tên ngắn duy nhất của hai full map, không coi đó là resolver asset tổng quát. [GetCurrentLevelName — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetCurrentLevelName?application_version=5.5)

Driver Color trong Lobby phải bị từ chối, không tự sửa enum để che lỗi authoring. Driver.EndPlay cũng không có quyền xóa sổ lượt đang đi qua cửa. Epic liệt kê level transition trong các nguyên nhân EndPlay; nếu thêm UI/binding, dọn chúng theo chủ Actor, không nhầm với EndVisit. [Actor Lifecycle — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

## 7. Dựng hai map và nối đường điều khiển

### 7.1. Đăng ký lớp và cấu hình map

Tích hợp bốn tệp, sửa export macro đúng module và build. Nếu UHT/compiler lỗi, dừng trước PIE; không thử một binary cũ rồi coi đó là kết quả mã mới.

Trong Project Settings → Maps & Modes → Game Instance Class, chọn GalleryVisitGameInstance, lưu cấu hình và bắt đầu phiên chơi mới. Các mục class, Game Default Map và Editor Startup Map được liệt kê riêng trong [Project Settings — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-section-of-the-unreal-engine-project-settings?application_version=5.6).

Với lớp native/module đúng tên, cấu hình tương ứng:

```ini
[/Script/EngineSettings.GameMapsSettings]
GameInstanceClass=/Script/GalleryCarry.GalleryVisitGameInstance
GameDefaultMap=/Game/Maps/L_VisitLobby
```

Nếu chọn Blueprint con hoặc module khác, đường class thay đổi; để editor lưu lựa chọn thay vì đoán chuỗi. Ghi map bắt đầu thật trong biên bản, không chỉ chụp ô Default Map.

Tạo hai map đúng đường ở mục 3.1. Mỗi map đặt một driver: Lobby đặt ConfiguredStop=Lobby, Color đặt ConfiguredStop=Color. Không giữ reference driver của map kia. Có thể dùng GameMode mặc định hiện có; không thêm bản sao sổ vào GameMode.

### 7.2. Graph gọi thử tối thiểu

Trong Level Blueprint mỗi map, tạo reference tới đúng driver đang chọn. Nối sự kiện phím tới hàm dưới đây; sau lệnh không travel, in bool trả về rồi GetStateText. Viewport cần focus và input không bị nơi khác tiêu thụ.

| Map / phím | Hàm và dữ kiện |
| --- | --- |
| Lobby, 1 | StartDemoVisit("Khach-A", true) |
| Lobby, 2 | MarkCurrentPanel("Panel_Intro") |
| Color, 2 | MarkCurrentPanel("Panel_Hue") |
| Color, 3 | MarkCurrentPanel("Panel_Light") |
| Hai map, T | TravelToOtherGallery() |
| Lobby, X | EndDemoVisit() |
| Lobby, N | StartDemoVisit("Khach-B", false) |
| Hai map, R | GetStateText() rồi Print String |

Không in “đã tới Color” sau TravelToOtherGallery. Không gọi Start từ Lobby.BeginPlay; quay về không là yêu cầu mở lượt mới. Không gắn AbandonPendingRecordIfStillHere vào một nút Back thường dùng: nó không hủy loading engine.

Muốn xem ID thay vì chỉ count: Get Game Instance → cast đúng class → ReadVisit → Break snapshot → kiểm tra bActive → duyệt StampIds và in từng Name. Getter trả snapshot; đọc lại sau lệnh, không tăng một count UI riêng.

### 7.3. Output ngoài Editor

Map trong Content Browser chưa chứng minh có trong bản phân phối. Đưa cả hai map vào cấu hình cook của bản thử, tạo output mới và chạy travel trên output đó. Build, cook và stage là các phần kiểm chứng khác nhau. [Packaging Your Project — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6)

Khi packaged lỗi, phân loại package path, nội dung cook, class cấu hình hay record chưa được xác nhận trước khi sửa logic sổ.

## 8. Ma trận nghiệm thu: cùng dữ kiện, khác cổng chứng cứ

### 8.1. Baseline một lượt đầy đủ

I là InstanceId; A/B là hai RunId thực, không hard-code các ký hiệu này.

| Mốc | Thao tác | Snapshot kỳ vọng | Bằng chứng cần ghi |
| --- | --- | --- | --- |
| C00 | Chạy Lobby mới | bActive=false, count=0, pending=false | InstanceId I; ActorMarker Lobby đầu |
| C01 | Phím 1 | Active, RunId A, Khach-A, Audio=true, Last=Lobby, count=0 | Giá trị RunId thực, bool Start=true |
| C02 | Phím 2 | count=1, có Panel_Intro | Mark=true; Added=1 |
| C03 | Phím 2 lần nữa | count vẫn 1 | Mark=true; Added=0 |
| C04 | Phím T | Có record A: Lobby→Color trước khi đích nhận | Ticket nguồn; không ghi “arrived” ở nguồn |
| C05 | Color BeginPlay | Cùng I/A/nhãn/audio; count=1; Last=Color; pending=false | ActorMarker mới; NewConfirmation=1 |
| C06 | Phím 2 rồi 3 ở Color | count=3, đủ ba ID | Hai lần Added=1, snapshot từng lần |
| C07 | Phím T ở Color, tới Lobby | I và A không đổi; count=3; Last=Lobby; pending=false | Ticket khác C04; ActorMarker Lobby mới |
| C08 | Phím X | bActive=false, count=0, pending=false | End=true; không diễn giải default Stop như phòng đã đến |
| C09 | Phím N | Cùng I; RunId B khác A; Khach-B; Audio=false; count=0 | Start=true; không còn stamp của A |

Không cộng count của C02, C03 và C06 thành một số tổng. Chúng là các snapshot liên tiếp của cùng sổ; ba là số phần tử duy nhất cuối lượt A.

Count=3 thiếu RunId chưa phân biệt đúng lượt với dữ liệu cũ. Ghi identity cùng snapshot.

### 8.2. Ca độc lập cho đầu vào và cấu hình sai

Mỗi hàng dưới bắt đầu bằng fixture mới hoặc tiền điều kiện ghi rõ. Không chạy một loạt lỗi rồi gộp ảnh cuối thành bằng chứng cho từng hàng.

| Ca | Tiền điều kiện và hành động | Kết quả kỳ vọng |
| --- | --- | --- |
| E01 | Lobby không có lượt, Start với toàn khoảng trắng | false, LABEL_LENGTH_OUTSIDE_1_32; sổ vẫn inactive |
| E02 | Lobby không có lượt, Start nhãn 33 ký tự ASCII | false; chưa có RunId lượt active |
| E03 | Lobby có A, Start B ngay | false, VISIT_ALREADY_ACTIVE; A và dấu không đổi |
| E04 | Lobby có A, Mark Panel_Hue | false, STAMP_NOT_ALLOWED_AT_SOURCE; count không đổi |
| E05 | Color mới mở trực tiếp, không có lượt | Mark và Travel trả false; Start chỉ được gọi ở Lobby |
| E06 | Driver Color đặt nhầm trong Lobby | ResolveContext từ chối; không sửa sổ theo enum cấu hình sai |
| E07 | Project còn dùng GameInstance mặc định | Báo CUSTOM_GAME_INSTANCE_NOT_CONFIGURED, không cast bỏ qua |
| E08 | World chơi mạng | Báo STANDALONE_FIXTURE_ONLY; không nhận đây là kết quả thử multiplayer |
| E09 | Sau C08, gọi Mark | false, NO_ACTIVE_VISIT; không tự tạo lượt từ getter hoặc thao tác nhận dấu |

Nhãn giới hạn 32 được mã đo bằng FString.Len, không phải bộ đếm grapheme hoàn chỉnh cho mọi hệ chữ. Trong fixture dùng nhãn ASCII cố định, nên ca 33 ký tự không mơ hồ. Một UI sản phẩm cần giới hạn theo ký tự hiển thị phải định nghĩa lại phép đo thay vì dựa vào chú thích “32 chữ” chung chung.

### 8.3. Ca pending và quan sát map đích

Điều kiện quan trọng là **có record pending thật**, không phải chờ đúng một số frame.

| Ca | Thiết lập / thao tác | Điều phải chứng minh |
| --- | --- | --- |
| P01 | Trong nhánh pending trước khi đích xác nhận, yêu cầu chuyển lần hai | TryBeginTransfer trả false, record/ticket đầu không đổi |
| P02 | Cùng thời điểm pending, thử Mark hoặc End | Không sửa dấu, không đóng lượt giữa handoff |
| P03 | Đích tải nhưng thiếu driver | Chưa có xác nhận ứng dụng; không tự xóa pending từ nguồn |
| P04 | Đích có driver sai ConfiguredStop | Context từ chối trước ObserveArrival; record giữ nguyên |
| P05 | Reload lại map đã xác nhận, không có pending | Same-stop hợp lệ, NewConfirmation=false; không tăng dấu |
| P06 | Mở map còn lại trực tiếp khi active mà không có record | ObserveArrival từ chối; không coi vị trí thật là chứng cứ có ý định hợp lệ |
| P07 | Record bị bỏ khi vẫn ở nguồn rồi engine vẫn tới đích | Đích không được tự xác nhận record đã bỏ; cần phục hồi có chủ đích |

Một lần chuyển nhanh có thể khiến người thử không kịp bấm phím trong pending. Khi đó **chưa có chứng cứ cho P01/P02**. Có thể kiểm tra native sổ bằng lời gọi trực tiếp trong một harness game-thread riêng và không gọi OpenLevel để tạo trạng thái logic pending, nhưng phải ghi rõ đó là phép kiểm tra state machine, không là phép thử tải map. Không thêm Sleep hoặc tải lớn ngẫu nhiên rồi coi đó là một cơ chế đồng bộ chính xác.

### 8.4. Phiếu chứng cứ chưa chạy

| Cổng | Bằng chứng cần thu | Hiện có |
| --- | --- | --- |
| Tích hợp | Engine patch/build, target, log UHT/compiler | NOT RUN |
| Travel baseline | C00–C09, map thực, InstanceId/RunId và snapshot | NOT RUN |
| Đầu vào/pending | Từng ca độc lập cùng lời gọi, lỗi và trạng thái sau | NOT RUN |
| Packaged | Output mới có hai map, log của đúng executable | NOT RUN |
| Reset/restart | Lượt B rỗng; phiên ứng dụng mới không có lượt | NOT RUN |

Build lỗi thì dừng runtime. Chỉ chạy PIE không được đánh packaged PASS. Map hiện nền nhưng thiếu driver chưa chứng minh ứng dụng đã nhận đúng sổ. Cột oracle không phải dữ liệu observed.

### 8.5. Đóng hồ sơ theo đúng cổng đã quan sát

Bộ đầu ra không chỉ là source: cần bốn tệp đã tích hợp, cấu hình GameInstance đã lưu, hai map có driver đúng enum, graph điều khiển và biên bản của đúng executable/phiên. Ghi engine patch/build đầy đủ, target/configuration, map bắt đầu, InstanceId và RunId; không ghép C05 của lượt PIE này với C07 của lượt khác. Các ID GUID là giá trị thu được, không thay chúng bằng I/A/B trong log gốc chỉ để nhìn giống bảng.

Năm cổng ở mục 8.4 hiện đều **NOT RUN**. Khi thực hành, phân loại kết luận theo loại bằng chứng:

- Build/UHT lỗi: lưu lỗi đầu tiên và dừng trước các cổng cần thực thi; không chạy binary cũ để điền kết quả mã mới.
- Harness native xác nhận pending: chỉ nhận kết quả state machine. Nó chưa kiểm tra package map, cấu hình cook, BeginPlay ở đích hoặc việc input được chuyển qua World mới.
- Color đã hiện nhưng không có log xác nhận: kiểm tra context/driver và record trước; chưa kết luận đã mất sổ hay đã đến đúng hợp đồng.
- Không quan sát được khoảng pending khi travel nhanh: giữ P01/P02 là chưa thử trong engine. Không chèn Sleep hoặc đổi oracle thành “sau một frame” để tạo bằng chứng giả.
- Qua hai map trong output mới: chỉ nhận packaged travel của output đó. Giữ tiến độ qua restart và đồng bộ mạng vẫn ngoài phạm vi; muốn nghiệm thu chúng phải có thiết kế và ca riêng.

Nếu một bước baseline lệch, giữ snapshot trước/sau cùng lỗi thực, đánh dấu bước đầu lệch và những bước chưa thể thực hiện. Không xóa pending hoặc gọi End/Start để làm ảnh cuối khớp count=3 rồi báo toàn bộ C00–C09 đạt. Các thao tác phục hồi làm thay đổi ca và cần hồ sơ riêng.

## 9. Xử lý lỗi mà không làm mất sự thật

### 9.1. Trước khi ghi record

Sai World, mode, map, không có lượt hoặc đang pending bị từ chối trước ticket mới. Không ClearVisit để chữa một lệnh sai. Start B khi A còn active phải trả lỗi và giữ A, không biến bấm nhầm thành mất tiến độ.

### 9.2. Sau khi gửi travel

True của driver không là kết quả load. Khi chưa tới đích, giữ RunId, Last và record; ghi log engine, map thực và package đã yêu cầu. Phân biệt thiếu map/output cook, cấu hình class sai và đích thiếu driver. Không retry vô hạn hoặc xóa lượt để che lỗi.

Fixture không triển khai mọi delegate lỗi engine, loading UI hay rollback travel. Phải ghi giới hạn này khi bàn giao.

### 9.3. Bỏ record không hủy tải

AbandonPendingRecordIfStillHere là thao tác chẩn đoán khi còn ở đúng nguồn và đã hiểu trạng thái engine. Không gọi theo timeout tùy tiện: trôi qua N giây chưa chứng minh travel không thể hoàn tất. Nếu không xác định được tình trạng, dừng ca và mở phiên thử mới. Một sản phẩm cần hủy/rollback phải có chính sách lỗi và fallback riêng.

### 9.4. Tách sổ khỏi UI

UI rỗng có thể do chưa dựng Widget hoặc chưa đọc snapshot mới. Hỏi sổ qua driver hiện tại, so RunId và các field trước khi kết luận mất dữ liệu. Không giữ Widget cũ trong GameInstance để che lỗi khởi tạo UI.

## 10. Vì sao chọn thiết kế này?

| Lựa chọn | Lý do | Đánh đổi |
| --- | --- | --- |
| Sổ giá trị ở GameInstance | Qua map không mang đối tượng cũ | Phải End/Start có chủ đích |
| Driver nhận ở map đích | Kiểm tra vị trí thực trước xác nhận | Mỗi map cần đúng một driver |
| Last tách PendingTo | Không báo thành công từ nguồn | Cần xử lý record chưa được nhận |
| InstanceId tách RunId | Phân biệt phiên ứng dụng với lượt | Log cần ghi cả hai |
| Whitelist dấu | Chặn ID lạ/sai phòng | Mở nội dung phải cập nhật rule |
| UI đọc snapshot, không đăng ký event | Không giữ binding tới UI cũ | Cần điểm đọc lại rõ ràng |

Có thể tách sổ sang GameInstanceSubsystem khi lớp quản lý quá nhiều trách nhiệm. Epic cung cấp lifetime initialize/deinitialize theo GameInstance; cơ chế ấy không tự đặt chính sách reset lượt hay ghi đĩa. [Programming Subsystems — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-subsystems-in-unreal-engine?application_version=5.6)

Đổi chỗ đặt hàm nhưng vẫn giữ Actor pointer xuyên map không sửa được mô hình sai.

### 10.1. Bàn giao ca đầu-cuối và nhánh ngoại lệ

Baseline nhận nhãn Khach-A, audio bật và chuỗi Intro → Hue → Light ở đúng phòng. Sản phẩm đầu-cuối là bốn tệp ở mục 4–6 cùng hai map/graph ở mục 7; đầu ra kỳ vọng là I/A không đổi qua travel, ba dấu duy nhất và sau End/Start là RunId mới với danh sách rỗng. Chính các bước C00–C09 nối đầu vào với đầu ra đó; một ảnh count cuối không thay toàn bộ ca.

Sáu lựa chọn trong bảng giải quyết những rủi ro khác nhau. Sổ giá trị tách dữ liệu khỏi World đã rời; driver mới tách người đọc khỏi dữ liệu; Last/Pending tách kết quả khỏi ý định; hai mã identity tách instance khỏi lượt; whitelist tách ID có nghĩa khỏi chuỗi bất kỳ; snapshot tách quyền đọc khỏi quyền sửa. Chúng không hoán đổi cho nhau: thêm RunId không khiến Actor cũ hợp lệ, còn đổi GameInstance sang Subsystem không bổ sung SaveGame hoặc replication.

**Ngoại lệ trước ghi:** ResolveContext kiểm tra World/Standalone/map rồi mới cast custom GameInstance; lỗi E06/E07 không được sửa bằng cách tự tạo một instance tạm. Start B khi A còn mở bị từ chối trước khi thay sổ. Ngoài bước TrimStartAndEnd đã định nghĩa, caller không tự cắt nhãn dài xuống 32 đơn vị để né validation; giữ lỗi của dữ kiện đã gửi.

**Ngoại lệ sau ghi:** TryBeginTransfer có thể đã tạo pending hợp lệ dù phía đích chưa đủ điều kiện xác nhận. Map tải lỗi, driver thiếu hoặc sai ConfiguredStop không làm nguồn tự ghi Last=Color. Giữ record để chẩn đoán; Abandon chỉ được dùng khi còn ở đúng nguồn và hiểu tình trạng engine, không là rollback tải. Nếu không xác định được trạng thái, dừng ca trong project thử thay vì retry vô hạn hoặc xóa tiến độ như một “cách sửa”.

**Biên không phải lỗi:** Mark trùng trả true/Added=false; reload đúng phòng khi không pending có thể trả true/NewConfirmation=false. Hai kết quả ấy không là dấu mới hoặc một lần travel mới. Caller phải xem cả cờ kết quả chi tiết và snapshot của lần gọi hiện tại; không suy từ bool true rằng mọi thao tác đều làm tăng tiến độ. Đây là các đường thiết kế trong mã, chưa có chứng cứ chúng đã chạy trong Unreal.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện / cách sai | Nguyên nhân / hệ quả | Cách sửa |
| --- | --- | --- |
| UI đọc Actor phòng cũ | Dữ liệu mang theo là đối tượng thuộc World cũ | Lưu ID/giá trị; map mới dựng cách hiển thị |
| Tự NewObject GameInstance mỗi map | Có sổ khác không thuộc instance đang chạy | Đăng ký lớp và lấy qua context |
| Reset trong Driver.EndPlay | Travel vô tình thành kết thúc lượt | Chỉ dọn driver; EndVisit tách biệt |
| Start từ Lobby.BeginPlay | Quay Lobby bị hiểu là tạo lượt mới | BeginPlay chỉ đọc/xác nhận |
| Gán Last trước OpenLevel | Ý định bị ghi như kết quả | Chỉ xác nhận ở đích |
| Duplicate làm UI tăng count dù mảng không đổi | Caller tự tăng bộ đếm và coi bool true là dấu mới | Đọc snapshot sau lệnh; Mark trùng hợp lệ có Added=false, không tăng số riêng |
| Pending hiển thị như phần trăm tải | Record chỉ ghi ý định ứng dụng, không đo tiến độ engine | Hiển thị chờ xác nhận; không đổi pending thành 100% khi OpenLevel trả về |
| Tự bỏ pending sau N giây | Đồng hồ bị dùng như chứng cứ tải đã thất bại, nhưng travel vẫn có thể hoàn tất | Giữ log và record; thiết kế chính sách lỗi/hủy riêng, không gọi Abandon theo timeout đoán |
| Driver Color đặt trong Lobby | Quyền cấp dấu dựa cấu hình sai | Giữ check, sửa đúng asset |
| Đọc Stop=Lobby khi inactive rồi báo đã tới Lobby | Giá trị mặc định của snapshot bị hiểu thành sự kiện xác nhận | Kiểm tra bActive trước; chỉ ghi arrival mới khi cờ NewConfirmation của ca phù hợp là true |
| Hai client dùng field cùng tên | Nhầm RAM riêng với replication | Thiết kế authoritative state riêng |
| Có UPROPERTY nên tưởng đã lưu đĩa | Reflection không là thao tác lưu | Schema và kết quả SaveGame riêng |
| PIE thành công nên báo packaged xong | Output có thể thiếu map/config | Chạy đúng output mới |
| UI còn nhãn A sau khi mở B | Cache không theo RunId hiện tại | Đọc snapshot mới; UI không là source of truth |

## 12. Bài thực hành độc lập

Các bài dưới đây dùng các ca riêng. Chỉ có yêu cầu thiết kế ở bài 6; không cần mở rộng fixture khi làm các bài còn lại.

### Bài 1. Chọn nơi đặt dữ liệu

Một tour ảo mới cần các mục sau:

1. Khách bật/tắt lời dẫn và giữ lựa chọn khi đi qua hai map trong cùng lượt.
2. Widget đang vẽ tên phòng.
3. Mã nội dung đã đọc, dùng để tô dấu ở phòng tiếp theo.
4. Kết quả đã được server xác nhận để mọi người chơi thấy.
5. Dữ liệu phải còn sau khi tắt rồi mở lại ứng dụng.

Với từng mục, chọn mô hình chịu trách nhiệm chính: sổ bằng giá trị qua map, đối tượng trình bày thuộc map, state mạng hoặc dữ liệu lưu lâu dài. Giải thích vì sao không gom cả năm vào một mảng UObject pointer của GameInstance.

### Bài 2. Dấu trùng trong một hành trình khác

Bắt đầu một lượt mới ở Lobby, count=0. Không nhận Intro. Chuyển đúng hợp đồng tới Color, gọi lần lượt:

- Mark Panel_Hue.
- Mark Panel_Hue.
- Mark Panel_Light.

Sau đó quay Lobby đúng hợp đồng và nhận Panel_Intro một lần.

Ghi count sau từng Mark, giá trị Added và danh sách cuối. Việc không nhận Intro trước khi rời Lobby có làm TryBeginTransfer tự từ chối không? Dựa vào đúng mã, không thêm quy tắc nghiệp vụ chưa được viết.

### Bài 3. Pending là ý định hay kết quả?

Đây là ca kiểm tra logic native trên game thread, **không gọi OpenLevel**:

- Lượt đang active, Last=Lobby, đã có Intro, không pending.
- BeginTransfer Lobby→Color được chấp nhận.
- Gọi Mark Intro, EndVisit, ObserveArrival Lobby, rồi ObserveArrival Color theo thứ tự đó.

Với mỗi lời gọi sau BeginTransfer, ghi true/false, count, Last và pending sau lời gọi. Hãy chỉ ra lời gọi nào thực sự cập nhật Last. Có được báo ca này đã thử thành công tải map hay không?

### Bài 4. Reset đúng lượt, giữ đúng instance

Ở Lobby đã có lượt A với hai dấu và không pending. Thực hiện:

1. StartDemoVisit nhãn B ngay.
2. EndDemoVisit.
3. StartDemoVisit nhãn B và lời dẫn tắt.
4. Đọc lại snapshot.

Ghi thay đổi của InstanceId, RunId, count và nhãn qua bốn bước. Những field default trong snapshot inactive có được dùng làm “lần đến Lobby mới” không? Giải thích.

### Bài 5. Phân loại lỗi cấu hình trước lỗi persistence

Có hai ca độc lập:

- Ca K: trong map Lobby, driver có ConfiguredStop=Color; custom GameInstance đã đăng ký đúng.
- Ca M: trong map Lobby, driver có ConfiguredStop=Lobby; project đang dùng lớp GameInstance mặc định.

Nêu lỗi đầu tiên ResolveContext trả ở mỗi ca và thay đổi có chủ đích cần làm. Vì sao không sửa cả hai bằng cách cho phép State=null rồi tạo GameInstance tạm?

### Bài 6. Hai yêu cầu mở rộng không được đánh đồng

Chủ sản phẩm bổ sung:

- Yêu cầu D: thoát ứng dụng, hôm sau mở lại vẫn thấy các dấu đã nhận.
- Yêu cầu N: hai người chơi thấy cùng một trạng thái tour do server quyết định.

Viết một bản thiết kế ngắn riêng cho D và N. Nêu dữ liệu nào có thể tái dùng từ snapshot, ranh giới nào phải thêm và hai loại bằng chứng mới cần thu. Không cần viết mã SaveGame hoặc RPC; không tuyên bố fixture hiện tại đã đáp ứng một trong hai yêu cầu.

## 13. Câu hỏi tự kiểm tra

1. Vì sao GameInstance tồn tại qua map nhưng lượt A vẫn cần một hàm End riêng?
2. Khác biệt giữa InstanceId và RunId là gì?
3. Một struct chỉ có FString, bool, enum, FGuid và TArray<FName> tránh loại phụ thuộc nào so với struct giữ Actor/Widget pointer?
4. True của TravelToOtherGallery chứng minh điều gì và chưa chứng minh điều gì?
5. Tại sao LastConfirmedStop không đổi trong TryBeginTransfer?
6. Gọi TryObserveArrival đúng map đang xác nhận khi không pending có làm tăng tiến độ không?
7. Added=false trong lần Mark duplicate có bắt buộc bool trả về phải false không?
8. AbandonPendingRecordIfStillHere có dừng một OpenLevel đã gửi không?
9. Vì sao không dùng snapshot cũ của UI để kết luận lượt hiện tại mất dữ liệu?
10. Một phiên PIE đi qua hai map có đủ chứng minh dữ liệu sống qua lần mở ứng dụng sau và đồng bộ hai client không?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành 1–6</summary>

**1.** Mục 1 và 3 dùng giá trị theo lượt; mục 2 thuộc map/UI. Mục 4 cần authoritative state và kênh mạng, mục 5 cần schema cùng thao tác lưu/đọc. UObject pointer không thay được ranh giới World, mạng và lưu đĩa; nó còn che quyền giữ của từng mục.

**2.** Ở Color, count lần lượt 1/1/2, Added 1/0/1; ba yêu cầu đều hợp lệ. Sau Intro tại Lobby, count=3, Added=1; thứ tự danh sách Hue, Light, Intro. BeginTransfer không đòi Intro: chỉ active, không pending và tuyến/phòng đúng. Muốn bắt buộc Intro phải thêm rule và test, không mô tả như hành vi có sẵn.

**3.** Sau BeginTransfer: 1/Lobby/pending. Mark=false, End=false, không đổi sổ. ObserveArrival Lobby=false vì record đích Color. ObserveArrival Color=true, NewConfirmation=true, count=1, Last=Color, pending=false. Chỉ lời gọi cuối đổi Last. Harness logic không chứng minh map tồn tại/được cook hoặc Actor đích đã chạy trong engine.

**4.** Start B đầu bị từ chối, A/hai dấu giữ nguyên. End làm inactive, count=0, nhãn/RunId default. Start tiếp tạo RunId B mới, nhãn B, audio=false, count=0. InstanceId không đổi. Stop mặc định khi inactive không là một sự kiện đến Lobby; xét bActive trước.

**5.** K: DRIVER_STOP_DOES_NOT_MATCH_MAP, sửa ConfiguredStop. M: CUSTOM_GAME_INSTANCE_NOT_CONFIGURED, chọn đúng class và bắt đầu phiên mới. Tạo GameInstance tạm tạo sổ khác không thuộc context trò chơi, che lỗi thay vì sửa cấu hình.

**6.** D tái dùng các giá trị thật sự cần lâu dài nhưng thêm schema/version, validation và kết quả ghi/đọc; pending ticket không tự là dữ liệu nên phục hồi. Thu chứng cứ qua thoát/mở thật và lỗi lưu/đọc. N cần server quyết định tiến độ, nơi công bố state và điều kiện UI được dùng; không tin snapshot local chỉ vì đủ dấu. Thu chứng cứ server/client đồng bộ và yêu cầu sai bị từ chối. Fixture không ghi đĩa và từ chối mạng, chưa đáp ứng D hoặc N.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–10</summary>

1. Lifetime engine dài hơn lượt nghiệp vụ; End ngăn lượt sau nhận dữ liệu cũ.
2. Một instance có thể mở nhiều lượt; mã instance và mã lượt trả lời hai câu khác nhau.
3. Tránh giữ trực tiếp đối tượng World/UI cũ; ID vẫn cần catalog diễn giải.
4. Chấp nhận record và gửi lời gọi; chưa chứng minh load/arrival thành công.
5. Last là xác nhận, PendingTo là ý định; gán sớm che lỗi tải.
6. Không. Cùng-phòng/no-pending trả true với NewConfirmation=false, không thêm tiến độ.
7. Không. Duplicate hợp lệ trả true/Added=false; phải tách hai ý nghĩa.
8. Không. Nó chỉ bỏ record; arrival muộn có thể bị từ chối.
9. Snapshot là bản sao tại một mốc. Hỏi sổ hiện tại và so RunId, không dùng UI cache làm sự thật.
10. Không. Qua map, qua restart và qua mạng là ba cổng có bằng chứng riêng.

</details>

## 15. Checklist nghiệm thu và phạm vi bàn giao

- [ ] Chỉ ra field nào có lifetime map, lượt, GameInstance và lần lưu lâu dài.
- [ ] Xác nhận project đang tạo đúng custom GameInstance, không tạo bản tạm từ driver.
- [ ] Rà cả struct và private fields để bảo đảm sổ không giữ Actor, Widget, World hoặc component của map cũ.
- [ ] Chạy baseline C00–C09 với đúng tên map, nhãn và ba mã dấu.
- [ ] Ghi InstanceId/RunId cùng snapshot, không chỉ chụp một count trên UI.
- [ ] Chứng minh duplicate Mark không thêm dấu và caller không tự tăng biến UI khác.
- [ ] Giữ Last ở nguồn sau yêu cầu, chỉ xác nhận ở đích qua context đúng.
- [ ] Phân biệt state-machine pending test với travel engine thật.
- [ ] Đối chiếu lỗi cấu hình driver và lớp GameInstance bằng hai ca độc lập.
- [ ] Không gọi ClearVisit từ EndPlay của driver hoặc getter UI.
- [ ] Nêu rõ thao tác bỏ record không hủy OpenLevel và không dùng timeout làm bằng chứng thất bại.
- [ ] Kiểm tra lượt mới rỗng trong cùng instance và lần mở ứng dụng mới rỗng theo đúng phạm vi không SaveGame.
- [ ] Tách kết quả PIE/standalone khỏi kết quả packaged; ghi NOT RUN cho cổng chưa chạy.
- [ ] Không công bố hỗ trợ multiplayer hoặc persistence trên đĩa từ fixture local này.

Bàn giao đạt trong phạm vi bài khi có đủ bốn tệp source, cấu hình class, hai map cùng graph gọi, ma trận dữ kiện và bằng chứng thực thi tương ứng. Việc tài liệu có sẵn code/mermaid không tự làm build hoặc runtime chuyển thành PASS.

## 16. Tài liệu tham khảo chính thức

1. [UGameInstance — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UGameInstance?application_version=5.5): vòng đời instance và header Engine/GameInstance.h; phân biệt standalone với các PIE instance.
2. [Gameplay Framework — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-framework-in-unreal-engine?application_version=5.6): vai trò GameInstance so với các lớp framework và giới hạn không replicate.
3. [UGameplayStatics::OpenLevel — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/OpenLevel?application_version=5.5): chữ ký trả void, context, level và options; không phải API trả kết quả load thành công.
4. [UGameplayStatics::GetCurrentLevelName — API Unreal Engine 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics/GetCurrentLevelName?application_version=5.5): tên level hiện tại và tùy chọn loại prefix.
5. [Actor Lifecycle — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): các ranh giới EndPlay, gồm level transition; đối chiếu trách nhiệm cleanup theo Actor.
6. [Saving and Loading Your Game — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/saving-and-loading-your-game-in-unreal-engine?application_version=5.6): điểm bắt đầu khi yêu cầu thật sự là lưu qua nhiều phiên ứng dụng, ngoài fixture hiện tại.
7. [Packaging Your Project — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/packaging-your-project?application_version=5.6): tách build/cook/stage và kiểm chứng output có nội dung map cần thiết.
8. [Programming Subsystems — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-subsystems-in-unreal-engine?application_version=5.6): hướng tổ chức chức năng theo lifetime, không thay quy tắc reset lượt.
9. [Project Settings: Maps & Modes — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/project-section-of-the-unreal-engine-project-settings?application_version=5.6): đối chiếu Game Instance Class và các map mặc định của project.

Toàn bộ nguồn trên được ghim rõ 5.5 hoặc 5.6. API 5.5 hỗ trợ đối chiếu chữ ký và hợp đồng đã nêu; khi tích hợp vào engine 5.6 của project vẫn cần rà header và build thật. Fixture triển lãm, ticket ứng dụng, oracle và bài tập là thiết kế học tập riêng; tài liệu Epic không chứng nhận bộ mã đã build/chạy thành công.
