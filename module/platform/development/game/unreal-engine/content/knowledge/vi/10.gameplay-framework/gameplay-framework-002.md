# GameMode và cách cấu hình luật cho từng màn chơi

> **Trọng tâm bài học:** Hai màn chơi có thể dùng cùng một thuật toán luật nhưng khác bộ tham số và khác lớp GameMode được chọn khi mở màn. **Nguyên tắc cốt lõi:** Đối chiếu riêng nguồn chọn lớp, cấu hình runtime đã chấp nhận và oracle của kịch bản; không sửa oracle để che việc World đang dùng sai bộ luật.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt lớp GameMode, Blueprint con chứa mặc định và instance GameMode phục vụ một World.
2. Chọn giữa mặc định toàn dự án và override của một map; nhận ra tùy chọn khởi chạy có thể làm kết quả khác giao diện editor.
3. Đặt tham số luật ở Class Defaults, kiểm tra chúng trước khi nhận thao tác và không trộn dữ liệu cấu hình với tiến độ của lượt đang chạy.
4. Giải thích vì sao một client không thể đọc tiến độ bằng cách lấy instance GameMode của server.
5. Tạo hai map dùng hai bộ luật từ cùng lớp C++, rồi đối chiếu trường hợp thành công, thất bại và cấu hình sai.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Gameplay Framework**, trong module phát triển và phát hành trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm học tập là một hoạt động sưu tập dấu tham quan trong triển lãm ảo, không cần chiến đấu, vật lý phức tạp, Niagara, asset tải ngoài hoặc dịch vụ trực tuyến. Phần trọng tâm là cấu hình đúng luật theo màn, không phải hoàn thiện một trò chơi multiplayer.

Mốc hướng dẫn giao diện là Unreal Engine **5.6**. Một số trang API được Epic cung cấp ở đường dẫn có phiên bản 5.5 hoặc trang hiện hành; bài ghi rõ nguồn để người học đối chiếu header engine đã cài. Bộ mã và ma trận dưới đây **chưa được build, chạy PIE, đóng gói hoặc kiểm thử trên engine thực tế trong quá trình biên soạn**. “Kỳ vọng” không phải log đã quan sát.

## 2. Ba thứ dễ bị gọi chung là GameMode

### 2.1. Lớp, cấu hình lớp và đối tượng đang chạy

Xét ba tên:

- `AGalleryMapRuleMode` là lớp C++ chứa thuật toán nhận dấu và kiểm tra cấu hình.
- `BP_GM_Garden` là Blueprint kế thừa lớp đó, đặt bộ luật Garden trong Class Defaults.
- Instance của `BP_GM_Garden` là đối tượng do engine tạo trong World gameplay áp dụng lớp ấy.

Sửa Blueprint không đồng nghĩa đang sửa đối tượng của một phiên PIE đã bắt đầu. Tương tự, một biến có kiểu `AGalleryMapRuleMode*` không chứng minh map đã chọn đúng Blueprint con. Cast tới lớp nền có thể thành công cho cả Garden và Archive. Vì thế fixture sẽ ghi cả đường dẫn lớp runtime và mã bộ luật, thay vì chỉ in “cast thành công”.

Đừng kéo một GameMode vào Level như kéo một chiếc bàn trưng bày. Hợp đồng của GameMode là được engine chọn và tạo khi khởi tạo màn cho gameplay. API của Epic nêu các nguồn chọn lớp là URL `?game=`, World Settings và mặc định của dự án; instance chỉ ở phía authority, không phải một Actor luật được nhân bản tới client. [AGameModeBase API, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase?application_version=5.5)

### 2.2. Cấu hình không phải tiến độ

Trong ví dụ, `RequiredStamps=3` là điều kiện hoàn thành của bộ luật. `CollectedStamps=2` là tiến độ một lượt. Hai giá trị không nên dùng chung một biến.

| Nhóm | Ví dụ | Nguồn | Được thay đổi trong fixture |
|---|---|---|---|
| Định danh cấu hình | `RuleSetId=Garden` | Blueprint Class Defaults | Trước phiên mới |
| Điều kiện | `RequiredStamps=3` | Blueprint Class Defaults | Trước phiên mới |
| Giới hạn | `MaxAttempts=4` | Blueprint Class Defaults | Trước phiên mới |
| Tập đầu vào hợp lệ | A, B, C, D | Blueprint Class Defaults | Trước phiên mới |
| Tiến độ | Đã nhận A và B | Instance gameplay | Qua hàm nhận lượt |
| Trạng thái | Active, Succeeded, Failed | Instance gameplay | Qua quy tắc chuyển trạng thái |

Không đánh dấu tiến độ là `EditDefaultsOnly` rồi mong nó là hồ sơ lưu riêng cho mỗi lần chạy. Ngược lại, không mở quyền sửa trực tiếp ngưỡng chiến thắng trong graph chỉ để UI cập nhật được số đếm.

### 2.3. Quyền quyết định và quyền trình bày

GameMode trong ca này quyết định một thao tác có tạo dấu hay kết thúc lượt hay không. Actor kịch bản chỉ gửi chuỗi đầu vào và đọc snapshot. Nó không tự tăng số dấu.

Nếu triển khai multiplayer sau này, thông tin chung để các client theo dõi cần một đường dữ liệu thích hợp, thường là GameState; dữ liệu riêng từng người cần chủ thể tương ứng như PlayerState. Điều đó không xảy ra chỉ vì hàm đọc GameMode được đánh dấu BlueprintPure. Tài liệu tổng quan của Epic phân biệt luật phía server với trạng thái được đồng bộ cho người tham gia. [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6)

## 3. Chọn luật cho map: thiết lập ít nguồn trước

### 3.1. Mặc định dự án và override của map

Có hai map học tập:

- `/Game/Maps/L_Garden` dùng luật mặc định Garden.
- `/Game/Maps/L_Archive` ghi rõ override Archive trong World Settings.

Đặt `BP_GM_Garden` ở **Project Settings → Maps & Modes → Default GameMode**. Mở `L_Garden` và để **GameMode Override = None**. Mở `L_Archive` rồi chọn `BP_GM_Archive` tại **World Settings → GameMode Override**. Compile Blueprint, lưu hai map và lưu cấu hình dự án.

Đây là hai nơi thiết lập được hướng dẫn trực tiếp trong tài liệu Epic. Blueprint con còn cho phép chỉnh các mặc định của hệ gameplay như Pawn hoặc PlayerController; việc chọn lớp không tự tạo nội dung còn thiếu cho những lớp đó. [Setting Up a Game Mode, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6)

Cần phân biệt:

- **Editor Startup Map:** editor mở map nào khi khởi động.
- **Game Default Map:** game mở map nào khi không chỉ định map khác.
- **Default GameMode:** luật dự phòng khi không có nguồn chọn cụ thể hơn.
- **GameMode Override:** lựa chọn lưu trong map đang chỉnh.

Các tên gần nhau nhưng trả lời câu hỏi khác nhau. Chọn đúng map ban đầu không chứng minh chọn đúng GameMode. Xem mô tả từng trường ở [Project Settings: Maps & Modes](https://dev.epicgames.com/documentation/unreal-engine/project-section-of-the-unreal-engine-project-settings?lang=en-US).

### 3.2. Bảng kỳ vọng của cấu hình nền

Trong bài thử nền, không dùng map prefix, class alias, URL `game`, override từ công cụ capture hoặc cấu hình dedicated server riêng.

| Map | Project default | Override trong map | Lớp kỳ vọng |
|---|---|---|---|
| L_Garden | BP_GM_Garden | None | BP_GM_Garden |
| L_Archive | BP_GM_Garden | BP_GM_Archive | BP_GM_Archive |
| L_Archive sau khi xóa override | BP_GM_Garden | None | BP_GM_Garden |
| L_Garden khi đổi project default sang Archive | BP_GM_Archive | None | BP_GM_Archive |

Hai hàng cuối là **ca thay đổi cấu hình có chủ đích**, không phải thiết lập bình thường. Chỉ chạy trên bản map thử hoặc nhớ phục hồi ngay, lưu lại và mở phiên mới. Đừng làm các thay đổi đó trong một lượt rồi gộp log như thể vẫn đang kiểm tra cùng điều kiện.

### 3.3. URL và cấu hình nâng cao

Một phiên khởi chạy có URL `?game=...` có thể chỉ định GameMode khác lựa chọn bạn đang nhìn trong map. API AGameModeBase **5.5** mô tả thứ tự ba nguồn ấy là URL, map override rồi project default. Đây là phạm vi mô tả của nguồn đã dẫn, không phải bảng ưu tiên đầy đủ cho mọi plugin hay cơ chế khởi chạy. Nếu đang chẩn đoán “đã chọn đúng nhưng chạy sai”, kiểm tra cả cách mở game, không chỉ mở World Settings.

Nếu thử URL trong ca riêng, dùng class reference thực và ghi options. Tên hiển thị Blueprint không tự trở thành alias.

Maps & Modes còn có **Game Mode Map Prefixes**, **Game Mode Class Aliases** và **Global Default Server Game Mode**. Trang Project Settings mô tả alias dành cho tên mode trong URL, prefix theo tên map và lựa chọn dự phòng riêng khi chạy dedicated server. Bài này cố ý để các nguồn đó không tác động. Không gán cho chúng một thứ tự ưu tiên tổng quát chưa đối chiếu với engine đang dùng.

## 4. Vòng đời của bộ luật

### 4.1. Khởi tạo cấu hình trước khi nhận đầu vào

Fixture dùng `InitGame` để kiểm tra bộ tham số và dựng dữ liệu runtime. Hàm này được gọi sớm, trước `PreInitializeComponents` của Actor; vì vậy mẫu không tìm UI, đọc Pawn đã spawn hoặc đòi các Actor khác hoàn tất BeginPlay ở đây. Chữ ký override và mốc gọi được công bố ở [AGameModeBase::InitGame](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/InitGame?application_version=5.5).

Các việc được làm:

1. Gọi `Super::InitGame`.
2. Xóa trạng thái riêng của fixture về giá trị biết được.
3. Nếu lớp nền đã báo lỗi qua `ErrorMessage` thì giữ lỗi, không nhận thao tác.
4. Kiểm tra miền tham số và danh sách trạm.
5. Chụp cấu hình được chấp nhận, chuyển phiên riêng của fixture sang Active.

Các việc không làm:

- Không tự gọi `InitGame` để reset.
- Không spawn HUD hoặc đòi một PlayerController cụ thể.
- Không đọc dữ liệu riêng client.
- Không đổi GameMode class của World đang chạy bằng cách gán một property.
- Không coi trạng thái Active của fixture là match state của `AGameMode`.

### 4.2. Vì sao vẫn gọi Super trong StartPlay?

Mẫu ghi dấu mốc cấu hình trong `StartPlay` rồi gọi `Super::StartPlay`. API mô tả hàm này chuyển tiếp tới việc bắt đầu BeginPlay của Actor. Bỏ lời gọi lớp nền có thể phá luồng khởi động bạn đang muốn quan sát. [AGameModeBase::StartPlay](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/StartPlay?application_version=5.5)

Ngay cả khi cấu hình riêng sai, mẫu vẫn cho vòng đời engine tiếp tục để Actor chẩn đoán có thể báo lỗi. Đó là chính sách của **ca học tập**, không phải chính sách phát hành một màn lỗi. Lượt nhận dấu bị khóa bằng `InvalidConfiguration`; không hề có lời hứa rằng engine đã hủy việc tải map.

Nếu sản phẩm cần chặn hẳn việc mở màn, cần thiết kế luồng lỗi và màn phục hồi riêng. Đừng suy ra hành vi hủy tải chỉ từ việc ghi `UE_LOG(Error)` hay đặt một enum.

### 4.3. GameModeBase hay GameMode?

Ca sưu tập dấu không cần các trạng thái match tích hợp. Nó dùng `AGameModeBase` và enum nhỏ do bài định nghĩa. Nếu dự án cần quy trình match chuẩn, hãy đánh giá `AGameMode` cùng lớp GameState tương ứng, thay vì đặt tên enum riêng giống engine rồi coi hai cơ chế là một. Epic mô tả quan hệ kế thừa và phần bổ sung match state trong [AGameMode API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameMode?application_version=5.5).

## 5. Sản phẩm mẫu: hai màn triển lãm, một thuật toán luật

### 5.1. Hai bộ luật, một thuật toán

| Trường | Garden | Archive |
|---|---|---|
| Blueprint con | BP_GM_Garden | BP_GM_Archive |
| RuleSetId | Garden | Archive |
| RequiredStamps | 3 | 2 |
| MaxAttempts | 4 | 3 |
| AllowedStations | A, B, C, D | A, B, C, D |
| Chuỗi nền | A, A, B, C | A, A, B, C |
| Kết quả cuối kỳ vọng | Succeeded, 3 dấu, 4 lượt | Succeeded, 2 dấu, 3 lượt |

Mỗi trạm hợp lệ chỉ cho một dấu. Một lần ghé lại trạm đã có dấu vẫn tốn một lượt nhưng không tăng dấu. Trạm không thuộc danh sách bị từ chối **trước khi tiêu lượt**. Khi đã thành công hoặc thất bại, mọi yêu cầu sau đó bị từ chối mà không sửa số đếm.

Sau một lượt hợp lệ, xét hoàn thành trước hết lượt. Vì vậy khi vừa đạt dấu cuối ở đúng lượt cuối, kết quả là thành công. Đây là lựa chọn luật được công bố, không phải đặc tính mặc định của Unreal.

### 5.2. Các trạng thái riêng của fixture

`Uninitialized` chỉ tồn tại trước khi cấu hình được xử lý. `InvalidConfiguration` khóa gameplay riêng khi bộ tham số sai. `Active` nhận lượt; `Succeeded` và `Failed` là hai trạng thái kết thúc.

`MaxAttempts` phải từ `RequiredStamps` tới 100. Danh sách trạm có 1–16 ID không rỗng, không trùng. Ngưỡng dấu phải từ 1 tới số trạm khác nhau. Giới hạn nhỏ giúp người đọc lập ma trận và tránh dùng dữ liệu tùy ý làm mờ mục tiêu bài.

Trạng thái kết thúc không tự mở lượt mới. Muốn thử lại, kết thúc phiên rồi mở phiên mới trong bài này. Không có nút reset giữa lượt hoặc tự đi map khác, nên người đọc có thể biết một dòng log thuộc thế hệ nào.

### 5.3. Đầu ra cần có

Một ca hợp lệ phải cho biết:

- Map gameplay đang chạy và class path của mode thực tế.
- Bộ tham số runtime đã chấp nhận.
- Kết quả từng yêu cầu, trạng thái và hai số đếm sau yêu cầu.
- Sự khác nhau giữa không đủ điều kiện chạy test và chạy được nhưng oracle không khớp.
- Những phần chưa kiểm chứng, đặc biệt multiplayer, save/load và packaged build.

Mã dưới gồm bốn tệp trong module C++ tên **MapRulesLab**. Nếu module có tên khác, thay macro `MAPRULESLAB_API` bằng macro export đúng; không đổi tên `.generated.h` tùy ý. Module cần các dependency thông thường `Core`, `CoreUObject`, `Engine`. Không cần module editor hoặc thư viện online.

### 5.4. GalleryMapRuleMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GalleryMapRuleMode.generated.h"

UENUM(BlueprintType)
enum class EMapRulePhase : uint8
{
    Uninitialized,
    InvalidConfiguration,
    Active,
    Succeeded,
    Failed
};

UENUM(BlueprintType)
enum class EMapVisitResult : uint8
{
    NotAuthoritative,
    NotActive,
    InvalidStation,
    Duplicate,
    StampRecorded,
    Completed,
    AttemptsExhausted
};

USTRUCT(BlueprintType)
struct MAPRULESLAB_API FMapRuleSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    FName RuleSetId = NAME_None;

    UPROPERTY(BlueprintReadOnly)
    int32 RequiredStamps = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 MaxAttempts = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 CollectedStamps = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 AttemptsUsed = 0;

    UPROPERTY(BlueprintReadOnly)
    EMapRulePhase Phase = EMapRulePhase::Uninitialized;
};

UCLASS(Blueprintable)
class MAPRULESLAB_API AGalleryMapRuleMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryMapRuleMode();

    virtual void InitGame(
        const FString& MapName,
        const FString& Options,
        FString& ErrorMessage) override;

    virtual void StartPlay() override;

    UFUNCTION(BlueprintCallable, Category = "Gallery Rules",
        BlueprintAuthorityOnly)
    EMapVisitResult SubmitStation(FName StationId);

    UFUNCTION(BlueprintPure, Category = "Gallery Rules")
    FMapRuleSnapshot ReadSnapshot() const;

    UFUNCTION(BlueprintPure, Category = "Gallery Rules")
    FString GetRuleConfigurationError() const;

protected:
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly,
        Category = "Gallery Rules")
    FName RuleSetId = FName(TEXT("Garden"));

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly,
        Category = "Gallery Rules", meta = (ClampMin = "1", ClampMax = "16"))
    int32 RequiredStamps = 3;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly,
        Category = "Gallery Rules", meta = (ClampMin = "1", ClampMax = "100"))
    int32 MaxAttempts = 4;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly,
        Category = "Gallery Rules")
    TArray<FName> AllowedStations;

private:
    bool ValidateConfiguration(FString& OutError) const;

    FName RuntimeRuleSetId = NAME_None;
    int32 RuntimeRequiredStamps = 0;
    int32 RuntimeMaxAttempts = 0;
    int32 AttemptsUsed = 0;

    TSet<FName> RuntimeAllowedStations;
    TSet<FName> CollectedStations;

    EMapRulePhase Phase = EMapRulePhase::Uninitialized;
    FString ConfigurationError;
};
```

`BlueprintReadOnly` không có nghĩa client có bản sao dữ liệu này. Các specifier ở đây phục vụ thiết kế API và editor; mẫu không khai báo replication cho snapshot. Snapshot là giá trị trả về cho caller hợp lệ đang ở cùng World authority.

### 5.5. GalleryMapRuleMode.cpp

```cpp
#include "GalleryMapRuleMode.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryMapRules, Log, All);

AGalleryMapRuleMode::AGalleryMapRuleMode()
{
    PrimaryActorTick.bCanEverTick = false;

    AllowedStations = {
        FName(TEXT("A")),
        FName(TEXT("B")),
        FName(TEXT("C")),
        FName(TEXT("D"))
    };
}

bool AGalleryMapRuleMode::ValidateConfiguration(
    FString& OutError) const
{
    OutError.Reset();

    if (RuleSetId.IsNone())
    {
        OutError = TEXT("RuleSetId must not be None.");
        return false;
    }

    if (AllowedStations.Num() < 1 || AllowedStations.Num() > 16)
    {
        OutError = TEXT("AllowedStations must contain 1..16 entries.");
        return false;
    }

    TSet<FName> UniqueIds;

    for (const FName Id : AllowedStations)
    {
        if (Id.IsNone() || UniqueIds.Contains(Id))
        {
            OutError = TEXT("Station IDs must be non-None and unique.");
            return false;
        }

        UniqueIds.Add(Id);
    }

    if (RequiredStamps < 1 || RequiredStamps > UniqueIds.Num())
    {
        OutError = TEXT("RequiredStamps exceeds the valid station count.");
        return false;
    }

    if (MaxAttempts < RequiredStamps || MaxAttempts > 100)
    {
        OutError = TEXT("MaxAttempts must be RequiredStamps..100.");
        return false;
    }

    return true;
}

void AGalleryMapRuleMode::InitGame(
    const FString& MapName,
    const FString& Options,
    FString& ErrorMessage)
{
    Super::InitGame(MapName, Options, ErrorMessage);

    RuntimeRuleSetId = NAME_None;
    RuntimeRequiredStamps = 0;
    RuntimeMaxAttempts = 0;
    RuntimeAllowedStations.Reset();
    CollectedStations.Reset();
    AttemptsUsed = 0;
    ConfigurationError.Reset();
    Phase = EMapRulePhase::Uninitialized;

    if (!ErrorMessage.IsEmpty())
    {
        ConfigurationError = ErrorMessage;
        Phase = EMapRulePhase::InvalidConfiguration;
        UE_LOG(LogGalleryMapRules, Error,
            TEXT("BASE_INIT_REJECTED map=%s error=%s"),
            *MapName, *ConfigurationError);
        return;
    }

    if (!ValidateConfiguration(ConfigurationError))
    {
        Phase = EMapRulePhase::InvalidConfiguration;
        UE_LOG(LogGalleryMapRules, Error,
            TEXT("RULE_CONFIG_REJECTED map=%s class=%s error=%s"),
            *MapName, *GetClass()->GetPathName(), *ConfigurationError);
        return;
    }

    RuntimeRuleSetId = RuleSetId;
    RuntimeRequiredStamps = RequiredStamps;
    RuntimeMaxAttempts = MaxAttempts;

    for (const FName Id : AllowedStations)
    {
        RuntimeAllowedStations.Add(Id);
    }

    Phase = EMapRulePhase::Active;

    UE_LOG(LogGalleryMapRules, Display,
        TEXT("RULE_CONFIG_READY map=%s class=%s rule=%s target=%d budget=%d"),
        *MapName, *GetClass()->GetPathName(),
        *RuntimeRuleSetId.ToString(),
        RuntimeRequiredStamps, RuntimeMaxAttempts);
}

void AGalleryMapRuleMode::StartPlay()
{
    UE_LOG(LogGalleryMapRules, Display,
        TEXT("RULE_STARTPLAY phase=%s"),
        *StaticEnum<EMapRulePhase>()->GetNameStringByValue(
            static_cast<int64>(Phase)));

    Super::StartPlay();
}

EMapVisitResult AGalleryMapRuleMode::SubmitStation(FName StationId)
{
    if (!HasAuthority())
    {
        return EMapVisitResult::NotAuthoritative;
    }

    if (Phase != EMapRulePhase::Active)
    {
        return EMapVisitResult::NotActive;
    }

    if (!RuntimeAllowedStations.Contains(StationId))
    {
        return EMapVisitResult::InvalidStation;
    }

    ++AttemptsUsed;

    const bool bDuplicate = CollectedStations.Contains(StationId);

    if (!bDuplicate)
    {
        CollectedStations.Add(StationId);
    }

    if (CollectedStations.Num() >= RuntimeRequiredStamps)
    {
        Phase = EMapRulePhase::Succeeded;
        return EMapVisitResult::Completed;
    }

    if (AttemptsUsed >= RuntimeMaxAttempts)
    {
        Phase = EMapRulePhase::Failed;
        return EMapVisitResult::AttemptsExhausted;
    }

    return bDuplicate
        ? EMapVisitResult::Duplicate
        : EMapVisitResult::StampRecorded;
}

FMapRuleSnapshot AGalleryMapRuleMode::ReadSnapshot() const
{
    FMapRuleSnapshot Snapshot;
    Snapshot.RuleSetId = RuntimeRuleSetId;
    Snapshot.RequiredStamps = RuntimeRequiredStamps;
    Snapshot.MaxAttempts = RuntimeMaxAttempts;
    Snapshot.CollectedStamps = CollectedStations.Num();
    Snapshot.AttemptsUsed = AttemptsUsed;
    Snapshot.Phase = Phase;
    return Snapshot;
}

FString AGalleryMapRuleMode::GetRuleConfigurationError() const
{
    return ConfigurationError;
}
```

Các TSet chỉ chứa ID giá trị, không giữ UObject; bản runtime là nội bộ instance, không có state static chia sẻ giữa hai map.

### 5.6. MapRuleScenario.h

Actor này là đầu vào thử có kiểm soát, không phải hệ tương tác cuối cùng. Nó chỉ chạy trong một World không phải client, không gửi RPC và không đại diện quyền của một người chơi mạng.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryMapRuleMode.h"
#include "MapRuleScenario.generated.h"

UCLASS()
class MAPRULESLAB_API AMapRuleScenario : public AActor
{
    GENERATED_BODY()

public:
    AMapRuleScenario();

protected:
    virtual void BeginPlay() override;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    TSubclassOf<AGalleryMapRuleMode> ExpectedModeClass;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    FName ExpectedRuleSetId = FName(TEXT("Garden"));

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    int32 ExpectedRequiredStamps = 3;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    int32 ExpectedMaxAttempts = 4;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    bool bRunSequence = true;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    TArray<FName> Sequence;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    EMapRulePhase ExpectedFinalPhase = EMapRulePhase::Succeeded;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    int32 ExpectedFinalStamps = 3;

    UPROPERTY(EditInstanceOnly, Category = "Rule Scenario")
    int32 ExpectedFinalAttempts = 4;
};
```

### 5.7. MapRuleScenario.cpp

```cpp
#include "MapRuleScenario.h"
#include "Engine/World.h"

DEFINE_LOG_CATEGORY_STATIC(LogMapRuleScenario, Log, All);

AMapRuleScenario::AMapRuleScenario()
{
    PrimaryActorTick.bCanEverTick = false;

    Sequence = {
        FName(TEXT("A")),
        FName(TEXT("A")),
        FName(TEXT("B")),
        FName(TEXT("C"))
    };
}

void AMapRuleScenario::BeginPlay()
{
    Super::BeginPlay();

    UWorld* World = GetWorld();

    if (World == nullptr)
    {
        UE_LOG(LogMapRuleScenario, Error, TEXT("SETUP_NO_WORLD"));
        return;
    }

    if (World->GetNetMode() == NM_Client)
    {
        UE_LOG(LogMapRuleScenario, Display,
            TEXT("CLIENT_SKIP: this fixture reads authority GameMode only."));
        return;
    }

    AGalleryMapRuleMode* Mode =
        Cast<AGalleryMapRuleMode>(World->GetAuthGameMode());

    if (Mode == nullptr)
    {
        UE_LOG(LogMapRuleScenario, Error,
            TEXT("SETUP_WRONG_MODE map=%s actual=%s"),
            *World->GetMapName(),
            *GetNameSafe(World->GetAuthGameMode()));
        return;
    }

    if (ExpectedModeClass.Get() == nullptr)
    {
        UE_LOG(LogMapRuleScenario, Error,
            TEXT("SETUP_EXPECTED_CLASS_REQUIRED"));
        return;
    }

    if (bRunSequence && (Sequence.Num() < 1 || Sequence.Num() > 32))
    {
        UE_LOG(LogMapRuleScenario, Error,
            TEXT("SETUP_SEQUENCE_REQUIRES_1_TO_32_STEPS"));
        return;
    }

    const FMapRuleSnapshot Before = Mode->ReadSnapshot();

    UE_LOG(LogMapRuleScenario, Display,
        TEXT("CONFIG map=%s actualClass=%s rule=%s target=%d budget=%d"),
        *World->GetMapName(), *Mode->GetClass()->GetPathName(),
        *Before.RuleSetId.ToString(),
        Before.RequiredStamps, Before.MaxAttempts);

    const bool bConfigMatches =
        Mode->GetClass() == ExpectedModeClass.Get()
        && Before.RuleSetId == ExpectedRuleSetId
        && Before.RequiredStamps == ExpectedRequiredStamps
        && Before.MaxAttempts == ExpectedMaxAttempts
        && Before.Phase == EMapRulePhase::Active
        && Before.CollectedStamps == 0
        && Before.AttemptsUsed == 0;

    if (!bConfigMatches)
    {
        UE_LOG(LogMapRuleScenario, Error,
            TEXT("SETUP_CONFIG_MISMATCH: no sequence submitted. error=%s"),
            *Mode->GetRuleConfigurationError());
        return;
    }

    if (!bRunSequence)
    {
        UE_LOG(LogMapRuleScenario, Display,
            TEXT("CONFIG_ONLY: no gameplay outcome checked."));
        return;
    }

    for (int32 Index = 0; Index < Sequence.Num(); ++Index)
    {
        const EMapVisitResult Result = Mode->SubmitStation(Sequence[Index]);
        const FMapRuleSnapshot After = Mode->ReadSnapshot();

        UE_LOG(LogMapRuleScenario, Display,
            TEXT("STEP=%d station=%s result=%s phase=%s stamps=%d attempts=%d"),
            Index + 1, *Sequence[Index].ToString(),
            *StaticEnum<EMapVisitResult>()->GetNameStringByValue(
                static_cast<int64>(Result)),
            *StaticEnum<EMapRulePhase>()->GetNameStringByValue(
                static_cast<int64>(After.Phase)),
            After.CollectedStamps, After.AttemptsUsed);
    }

    const FMapRuleSnapshot Final = Mode->ReadSnapshot();
    const bool bFinalMatches =
        Final.Phase == ExpectedFinalPhase
        && Final.CollectedStamps == ExpectedFinalStamps
        && Final.AttemptsUsed == ExpectedFinalAttempts;

    if (bFinalMatches)
    {
        UE_LOG(LogMapRuleScenario, Display,
            TEXT("FINAL_EXPECTATION_MATCHED: compare every STEP separately."));
    }
    else
    {
        UE_LOG(LogMapRuleScenario, Error,
            TEXT("FINAL_EXPECTATION_MISMATCH"));
    }
}
```

`GetAuthGameMode` chỉ cung cấp instance authority phù hợp; overload có thể trả null, đặc biệt trên client. Mẫu kiểm tra World, vai trò và cast trước khi đọc, không dùng một con trỏ mặc định từ nơi khác để lấp chỗ trống. [UWorld::GetAuthGameMode API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/GetAuthGameMode?application_version=5.5)

Actor không tự kiểm tra oracle của từng STEP. Dòng `FINAL_EXPECTATION_MATCHED` chỉ nói ba trường cuối khớp cấu hình kỳ vọng của Actor. Người chạy vẫn phải đối chiếu từng STEP với bảng, vì hai thuật toán sai khác nhau có thể tình cờ kết thúc bằng cùng số đếm.

## 6. Tạo hai Blueprint và hai màn chơi

### 6.1. Tích hợp mã trước khi cấu hình asset

Thêm đủ bốn tệp vào module C++ `MapRulesLab` hoặc thay export macro cho module thực. Kiểm tra dependency `Core`, `CoreUObject`, `Engine` và generated include cuối header. Build target Editor trước khi tạo Blueprint; nếu UHT/compiler lỗi, giữ lỗi đầu tiên và dừng.

Bộ mã là artifact đề xuất. Blueprint và map còn phải tạo trong editor thật; không có asset nhị phân hoặc log build đính kèm.

### 6.2. Class Defaults của hai Blueprint

Tạo:

- `/Game/Rules/BP_GM_Garden`.
- `/Game/Rules/BP_GM_Archive`.

Cả hai trực tiếp kế thừa `AGalleryMapRuleMode`. Nhập đủ các trường theo bảng bộ luật, kể cả danh sách AllowedStations. Dùng đúng `A`, `B`, `C`, `D`; không dùng nhãn mô tả như “Station A” ở một bên rồi gửi “A” ở bên kia.

Compile/save cả hai Blueprint. Giữ các lớp phụ trợ framework giống nhau trong ca; không cần Pawn hoặc HUD riêng để kiểm tra log.

### 6.3. Map Garden

Tạo hoặc chọn một map thử sạch `L_Garden`. Cấu hình:

- Default GameMode của project: `BP_GM_Garden`.
- GameMode Override của map: `None`.
- Một và chỉ một instance `AMapRuleScenario`.
- Expected Mode Class của Actor: `BP_GM_Garden`.
- Expected Rule Set Id: `Garden`.
- Expected Required Stamps: `3`.
- Expected Max Attempts: `4`.
- Sequence: `A, A, B, C`.
- Expected Final Phase: `Succeeded`.
- Expected Final Stamps: `3`.
- Expected Final Attempts: `4`.

Lưu map. Không cần một Actor “GameMode” thứ hai trong Outliner. Class reference ở Scenario là **oracle**, không phải nguồn chọn GameMode cho World: đổi Expected Mode Class sang Archive không khiến World tự chuyển sang Archive.

### 6.4. Map Archive

Tạo `L_Archive`; có thể sao chép map thử nhưng phải rà lại cấu hình Actor. Chọn:

- Project default vẫn là `BP_GM_Garden`.
- GameMode Override của map: `BP_GM_Archive`.
- Expected Mode Class: `BP_GM_Archive`.
- Expected Rule Set Id: `Archive`.
- Expected Required Stamps: `2`.
- Expected Max Attempts: `3`.
- Sequence vẫn là `A, A, B, C`.
- Expected Final Phase: `Succeeded`.
- Expected Final Stamps: `2`.
- Expected Final Attempts: `3`.

Lưu map. Nếu copy Actor Garden nhưng quên đổi oracle, báo `SETUP_CONFIG_MISMATCH` là một kết quả có ích: bộ kiểm tra chưa gửi thao tác vào mode không khớp. Đừng bỏ phần so sánh lớp để làm mất cảnh báo này.

### 6.5. Điều kiện chạy thử nền

Chạy local một người, không URL `game`, chỉ một Scenario và không caller khác gửi lượt. Mỗi ca bắt đầu phiên mới. Hai scenario cùng sửa một mode sẽ làm sai ngân sách so với bảng.

Ghi rõ World và vai trò của log. Map name PIE có thể kèm phần nhận diện phiên; giữ cả asset map đã chọn lẫn tên runtime thay vì sửa log cho khớp chuỗi ngắn. Không trộn log của nhiều phiên.

## 7. Ma trận kỳ vọng: trước khi nhìn log

### 7.1. Garden với A, A, B, C

Bắt đầu với `Active, stamps=0, attempts=0`.

| Bước | Yêu cầu | Kết quả trả về kỳ vọng | Phase sau bước | Dấu | Lượt |
|---|---|---|---|---:|---:|
| 1 | A | StampRecorded | Active | 1 | 1 |
| 2 | A | Duplicate | Active | 1 | 2 |
| 3 | B | StampRecorded | Active | 2 | 3 |
| 4 | C | Completed | Succeeded | 3 | 4 |

Ở bước 4, vừa đạt ngưỡng 3 vừa chạm giới hạn 4. Luật xét hoàn thành trước kiểm tra hết ngân sách nên Succeeded. Nếu code đảo thứ tự, hành vi thay đổi và bảng này sẽ bắt được khác biệt.

### 7.2. Archive với cùng chuỗi

| Bước | Yêu cầu | Kết quả trả về kỳ vọng | Phase sau bước | Dấu | Lượt |
|---|---|---|---|---:|---:|
| 1 | A | StampRecorded | Active | 1 | 1 |
| 2 | A | Duplicate | Active | 1 | 2 |
| 3 | B | Completed | Succeeded | 2 | 3 |
| 4 | C | NotActive | Succeeded | 2 | 3 |

Bước 4 không được tạo dấu thứ ba và không tiêu lượt thứ tư. Việc Actor vẫn gửi yêu cầu không có nghĩa GameMode phải nhận. Phân biệt “caller đã gọi” với “luật đã chấp nhận” là phần quan trọng của một API gameplay.

Hai bảng có cùng đầu vào và thuật toán; khác nhau vì cấu hình được chọn khi mở map. Nếu Garden và Archive cùng cho bảng Garden, nghi vấn đầu tiên là chọn sai Blueprint hoặc defaults chưa lưu, không phải thuật toán TSet tự nhớ map cũ.

### 7.3. Ca thất bại độc lập

Với chuỗi `A, A, A, A`:

- Garden: dấu giữ ở 1; bước 4 là `AttemptsExhausted`, phase Failed, attempts 4.
- Archive: bước 3 đã `AttemptsExhausted`, phase Failed, stamps 1, attempts 3; bước 4 là NotActive.

Đổi Expected Final Phase thành Failed và hai số cuối đúng bộ luật trong **map thử của ca này**, rồi mở phiên mới. Không chạy tiếp chuỗi thất bại sau chuỗi thành công trên cùng mode và mong nó làm lượt “thua ngược”.

### 7.4. Ca trạm không hợp lệ

Dùng `X, A, B, C` với X không nằm trong AllowedStations:

- Garden: X trả InvalidStation, vẫn 0 dấu/0 lượt; A và B lần lượt tăng; C hoàn tất ở 3 dấu/3 lượt.
- Archive: X bị bỏ qua về số đếm; A rồi B hoàn tất ở 2 dấu/2 lượt; C bị NotActive.

Cấu hình ExpectedFinalAttempts cho ca này là 3 ở Garden và 2 ở Archive. Không để oracle của chuỗi nền là 4 hoặc 3 rồi coi mismatch là thuật toán sai.

### 7.5. Ca cấu hình bị từ chối

Trên một Blueprint thử riêng hoặc bản sao map thử, đặt AllowedStations thành `A, A, B`. Danh sách có phần tử lặp nên ValidateConfiguration phải từ chối. Đầu ra cần tìm là `RULE_CONFIG_REJECTED` và snapshot `InvalidConfiguration`; Scenario dừng ở setup, không gửi chuỗi.

Không sửa Blueprint dùng chung trong lúc có một ca khác đang cần defaults bình thường. Sau thử, phục hồi, compile, save và mở phiên mới. `ClampMin` và `ClampMax` là hỗ trợ editor, không thay cho validation trong mã. Kiểm tra danh sách lặp cũng không thể được một ô nhập số xử lý thay.

## 8. Vì sao thiết kế theo cách này?

### 8.1. Cùng thuật toán, khác defaults

Chênh lệch Garden/Archive là dữ liệu: ngưỡng dấu và ngân sách lượt. Tạo hai thuật toán sao chép vào hai Level Blueprint sẽ gây hai nơi phải sửa khi thay chính sách lượt trùng. Blueprint con làm rõ “biến thể cấu hình” trong khi lớp nền giữ logic.

Khi luật thực sự khác thuật toán, ví dụ Archive yêu cầu thứ tự A → B thay vì chỉ đủ hai trạm khác nhau, hai số hiện có không mô tả được luật mới. Lúc đó cần một mô hình khác hoặc điểm mở rộng có hợp đồng, không nên nhồi thêm tên map vào các câu if để giả vờ mọi thứ vẫn là tham số.

### 8.2. Chụp cấu hình sau validation

Chụp cấu hình giúp lượt giữ một hợp đồng nhất quán. Đánh đổi là sửa defaults không có hiệu lực tức thì: phải mở phiên mới. Nếu sản phẩm cần đổi luật động, hãy thiết kế phiên bản luật và chuyển đổi tiến độ, không suy ra cơ chế đó từ reflection.

### 8.3. Tách thất bại gameplay với lỗi thiết lập

Failed nghĩa là đã chơi dưới bộ luật hợp lệ và tiêu hết lượt mà chưa đủ dấu. InvalidConfiguration nghĩa là bộ luật chưa đủ điều kiện nhận gameplay. Trộn hai trạng thái sẽ làm bảng thống kê “người chơi thất bại” nhận cả lỗi của người cấu hình map.

Tương tự, `SETUP_CONFIG_MISMATCH` không chứng minh thuật toán tính dấu sai. Đó là cổng dừng vì chưa kiểm chứng được đúng map/mode/dữ kiện ban đầu. Chỉ sau khi qua cổng đó mới diễn giải các STEP.

### 8.4. Một nơi ghi tiến độ

Caller không được gán trực tiếp số dấu, phase hoặc ngân sách runtime. Các trường đó private trong C++. Hành động đi qua SubmitStation để mọi nguồn gọi có cùng chính sách.

Điều này chưa tạo hệ thống chống gian lận hoặc xác minh vị trí nhân vật. Một sản phẩm mạng còn phải xác thực ai có quyền yêu cầu, việc ghé trạm có thật theo quy tắc game không và yêu cầu có thuộc phiên hiện tại không. Fixture không triển khai giao tiếp mạng nên không được quảng bá như một cơ chế bảo mật multiplayer hoàn chỉnh.

### 8.5. Snapshot là dữ liệu, không phải quyền ghi

ReadSnapshot trả bản sao gồm các giá trị. Caller có thể sửa bản sao trong biến của mình mà không sửa GameMode. Điều đó giúp giao diện hoặc log không trở thành nguồn ghi tiến độ ngoài ý muốn.

### 8.6. Bàn giao ca mẫu và các nhánh dừng

Bộ sản phẩm đầu-cuối gồm bốn tệp C++ ở mục 5, hai Blueprint đã cấu hình, hai map đã lưu và hồ sơ riêng của từng ca ở mục 7. Garden nhận `A, A, B, C` và kỳ vọng 3 dấu/4 lượt/Succeeded; Archive nhận cùng chuỗi nhưng kỳ vọng 2 dấu/3 lượt/Succeeded, với yêu cầu C cuối bị NotActive. Đầu ra cần bàn giao là cấu hình asset cùng log từng bước của đúng phiên, không phải chỉ ảnh hai ô GameMode Override.

Năm lựa chọn ở mục 8.1–8.5 liên kết với các cổng khác nhau: Blueprint con tránh nhân đôi thuật toán; snapshot cấu hình tránh đổi luật giữa lượt; enum tách lỗi thiết lập khỏi thua gameplay; API ghi duy nhất giữ thứ tự tiêu lượt; snapshot giá trị không trao quyền sửa mode. Chúng có đánh đổi: fixture không đổi luật động, không reset giữa lượt và không đồng bộ snapshot cho client. Một sản phẩm cần các khả năng ấy phải đổi hợp đồng và kiểm chứng riêng, không chỉ thêm quyền BlueprintReadWrite.

| Tình huống | Hành vi của mã hiện có | Kết luận được phép và cổng dừng |
|---|---|---|
| Class đúng nhưng target/budget oracle sai | `bConfigMatches` sai, ghi SETUP_CONFIG_MISMATCH, chưa gửi sequence | Chưa có phép thử thuật toán; tìm nguồn cấu hình hoặc oracle sai trước khi chạy lại |
| Config có trạm lặp hoặc target không khả thi | Validation từ chối, phase InvalidConfiguration; Scenario không qua setup Active | Đây là lỗi bộ luật, không tính là một lượt Failed của khách |
| Cấu hình đúng nhưng `bRunSequence=false` | Ghi CONFIG_ONLY rồi trả về | Chỉ có chứng cứ cấu hình của lượt đó; chưa thử hoàn thành, hết lượt hoặc yêu cầu terminal |
| Oracle cuối khớp nhưng một STEP lệch | Scenario vẫn có thể ghi FINAL_EXPECTATION_MATCHED | Đối chiếu tay nhận ca FAIL ở bước lệch đầu tiên; không đổi oracle để hợp thức hóa |
| Không có World, sai lớp hoặc thiếu ExpectedModeClass | Các nhánh setup trả sớm, không dereference để tiếp tục | Giữ lỗi đầu tiên và đánh các cổng sau là chưa thực hiện |

Nhánh lỗi của `Super::InitGame` giữ `ErrorMessage` làm ConfigurationError và không nhận luật riêng. Nó khác với nhánh validation cục bộ chỉ ghi lỗi và khóa gameplay của fixture. Không suy rằng cả hai đều làm map tiếp tục, cũng không suy rằng cả hai đều hủy tải map; phải ghi nhánh thực tế và điều kiện engine tương ứng. Trong bài chưa có bằng chứng runtime cho bất kỳ nhánh nào.

Một lượt thu bằng chứng chỉ được kết luận trong phạm vi ca đã chạy. Nếu build/UHT lỗi, các cổng runtime giữ **NOT RUN**. Nếu dùng CONFIG_ONLY, giữ các cổng chuỗi/biên ở NOT RUN dù class và defaults đã quan sát đúng. Nếu chọn sai class, sửa nguồn chọn có chứng cứ, lưu và mở phiên mới; chỉ sửa ExpectedModeClass khi đặc tả của ca thực sự thay đổi, không vì muốn dòng setup hết báo lỗi.

## 9. Chẩn đoán có thứ tự, không đổi mọi thứ cùng lúc

### 9.1. Luồng tìm nguyên nhân

```mermaid
flowchart TD
    Open["Mở một phiên mới với map đã lưu"] --> Role["Xác định World và vai trò"]
    Role --> IsClient{"Đây là client?"}
    IsClient -->|Có| Skip["Không đọc instance GameMode tại client"]
    IsClient -->|Không| Mode["Lấy mode authority của chính World"]
    Mode --> Type{"Cast và class path đúng?"}
    Type -->|Không| Select["Kiểm tra URL, map override, project default"]
    Select --> Save["Sửa nguồn chọn, lưu và mở phiên mới"]
    Type -->|Có| Config{"Cấu hình runtime và oracle khớp?"}
    Config -->|Không| Defaults["Kiểm tra defaults, validation và Actor kỳ vọng"]
    Defaults --> Save
    Config -->|Có| Steps["Gửi chuỗi duy nhất, đối chiếu từng STEP"]
    Steps --> Outcome{"Chuyển trạng thái khớp bảng?"}
    Outcome -->|Không| Rule["Rà thứ tự tiêu lượt, thêm dấu, hoàn thành"]
    Outcome -->|Có| Evidence["Ghi bằng chứng và giới hạn của lần chạy"]
```

Sơ đồ không bảo rằng mọi lỗi đều do cấu hình. Nó giúp tránh sửa thuật toán trước khi biết đúng lớp và dữ kiện đang chạy. Một instance đúng lớp vẫn có thể có defaults sai; một kết quả cuối đúng vẫn có thể che lỗi ở bước giữa.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể có | Hệ quả | Cách xử lý trong ca này |
|---|---|---|---|
| Archive luôn dùng ngưỡng 3 | Map chưa lưu override hoặc đang chạy map khác | Dữ liệu đúng của Garden bị hiểu là thuật toán Archive sai | Ghi map, class path và rule ID; kiểm tra chính map gameplay rồi lưu/mở phiên mới |
| Cast thành công nhưng vẫn sai bộ luật | Cả hai Blueprint cùng lớp nền | Một phép kiểm tra kiểu quá rộng che lựa chọn sai | So lớp thực tế với ExpectedModeClass và đối chiếu ba trường cấu hình |
| Client không tìm thấy GameMode | Đang đòi instance chỉ có ở authority | Dereference rỗng hoặc sửa sai cấu trúc lớp | Giữ nhánh CLIENT_SKIP; thiết kế dữ liệu client riêng ngoài fixture |
| Thay ExpectedModeClass nhưng mode không đổi | Nhầm oracle với nơi chọn luật | Người thử sửa bộ kiểm tra thay vì cấu hình World | Chọn mode tại Project Settings hoặc World Settings, không tại Actor scenario |
| Hai scenario khiến lượt tiêu nhanh | Cùng sửa một bộ tiến độ trong World | Không còn chuỗi đầu vào cố định như bảng | Chỉ để một Scenario và không có caller khác trong bài thử |
| Đổi Class Defaults khi đang PIE mà snapshot không đổi | Runtime đã chụp cấu hình lúc InitGame | Tưởng property không cập nhật hoặc engine cache sai | Kết thúc lượt, compile/save, mở phiên mới; không vá bằng đọc defaults liên tục |
| Bước cuối Garden bị Failed | Kiểm tra hết lượt trước hoàn thành | Ca thắng ở đúng ngân sách bị xử thua | Giữ thứ tự công bố: tiêu lượt, thêm dấu, kiểm tra hoàn thành, rồi mới hết lượt |
| Unknown station làm mất lượt | Validation đặt sau tăng AttemptsUsed | Người chơi mất tài nguyên cho đầu vào bị từ chối | Kiểm tra whitelist trước mọi thay đổi, đối chiếu ca X |
| Cấu hình lặp A vẫn được nhận | Chỉ kiểm tra Num của array | Ngưỡng có vẻ khả thi nhưng số ID khác nhau không đủ | Xây tập duy nhất khi validation và từ chối phần tử trùng |
| Có log cuối khớp nên bỏ qua các STEP | Oracle cuối quá hẹp | Thuật toán sai có thể tình cờ cùng tổng | Đối chiếu cả kết quả trả về và hai số đếm ở từng bước |
| Actor khác không chạy BeginPlay | Override StartPlay bỏ Super hoặc có lỗi khởi động khác | Thiếu log bị quy nhầm cho GameMode class | Rà chuỗi khởi động và lỗi đầu tiên; không tự gọi BeginPlay để chữa |
| Sau chuyển màn vẫn dùng tham chiếu mode cũ | Cache vượt vòng đời World mà không có hợp đồng | Gọi nhầm phiên hoặc tham chiếu không còn dùng được | Lấy lại từ World hiện hành ở điểm tích hợp; không dùng GameMode làm kho tồn tại xuyên map |

## 11. Bài thực hành độc lập

Mỗi bài bắt đầu từ dữ kiện riêng dưới đây. Không cộng dồn số dấu hoặc ngân sách giữa các bài, không dùng kết quả đã hoàn tất của bài trước làm trạng thái đầu.

### Bài 1. Nguồn chọn lớp và oracle

Project default là Garden. Map `L_Archive` có override Archive. Không dùng URL, prefix, alias hoặc dedicated-server default riêng.

1. Lớp nào được kỳ vọng cho map Archive?
2. Nếu Actor sao chép từ Garden vẫn để ExpectedModeClass Garden, chương trình phải làm gì trước chuỗi?
3. Nếu chỉ đổi ExpectedModeClass Archive nhưng quên ExpectedRequiredStamps còn 3, điều gì xảy ra?
4. Nêu hai bằng chứng runtime giúp phân biệt sai mode với đúng mode nhưng sai defaults.

### Bài 2. Lượt cuối cùng

Dùng Garden: ngưỡng 3, ngân sách 4, whitelist A–D. Gửi chuỗi mới `A, B, B, C`.

Lập bảng result, phase, stamps và attempts sau từng bước. Giải thích vì sao bước cuối không bị Failed. Sau đó giả sử đổi thứ tự hai câu kiểm tra cuối trong SubmitStation; xác định hàng đầu tiên sẽ khác và lý do đó là thay đổi luật chứ không phải tối ưu vô hại.

### Bài 3. Đầu vào bị từ chối

Dùng Archive, chuỗi mới `None, A, X, A, B`; None và X không thuộc whitelist.

1. Điền hai số đếm sau từng bước.
2. Bước nào có kết quả AttemptsExhausted hoặc Completed?
3. Viết ExpectedFinalStamps, ExpectedFinalAttempts, ExpectedFinalPhase cho Scenario.
4. Vì sao không được dùng số phần tử Sequence làm số lượt đã tiêu?

### Bài 4. Cấu hình không thể chơi

Một Blueprint có RuleSetId `Mini`, AllowedStations `A, B`, RequiredStamps `3` và MaxAttempts `5`.

1. Điều kiện validation nào bị vi phạm?
2. Tăng MaxAttempts lên 20 có giải quyết vấn đề không?
3. Phân biệt InvalidConfiguration với Failed trong báo cáo của ca này.
4. Đề xuất hai cách chỉnh cấu hình hợp lệ mà không sửa thuật toán; mỗi cách phải ghi đủ bộ số và danh sách trạm.

### Bài 5. Điều tra hai map có cùng log

Bạn chạy Garden rồi Archive trong hai phiên riêng. Cả hai ghi class path của Garden, rule Garden, target 3, budget 4. Trong editor, Archive đang hiển thị override Archive; chưa biết map đã lưu hay URL khởi chạy.

Đưa ra thứ tự điều tra tối đa năm bước. Với mỗi bước, nêu dữ kiện cần thu và kết luận nào chưa được phép rút ra. Không đề xuất xóa toàn bộ cache, đổi framework hoặc viết lại SubmitStation ngay từ đầu.

### Bài 6. Tách quan sát phía client

Một Widget trong client muốn hiển thị dấu chung của hoạt động. Người phát triển lấy GameMode, cast và đọc ReadSnapshot; khi null thì tạo GameMode mới để “khôi phục”.

Chỉ ra hai sai lầm về quyền sở hữu hoặc vòng đời. Phác thảo hướng thiết kế dữ liệu đúng ở mức vai trò, không cần triển khai RPC hoặc replication trong bài này. Nêu thêm vì sao việc fixture chạy được trong single-player chưa xác nhận giải pháp Widget mạng là đúng.

## 12. Câu hỏi tự kiểm tra

1. Một biến TSubclassOf của Actor Scenario có chọn GameMode cho World không?
2. Vì sao kiểm tra cast tới AGalleryMapRuleMode chưa đủ xác nhận đúng Garden hay Archive?
3. InitGame của fixture có nên tìm một Widget đã hoàn tất BeginPlay không?
4. Có thể bỏ Super::StartPlay vì “đã tự khởi tạo luật” không? Nêu trách nhiệm đang bị bỏ qua.
5. Bốn lần gọi SubmitStation có luôn bằng bốn lượt đã tiêu không?
6. BlueprintReadOnly hoặc BlueprintPure có tự tạo dữ liệu GameMode trên client không?
7. GameMode Override của một map và ExpectedModeClass của Scenario khác nhau ở đâu?
8. Tại sao RequiredStamps và CollectedStamps không được là cùng một biến?
9. Cấu hình riêng sai đã log Error có đồng nghĩa engine chắc chắn hủy tải map không?
10. Dòng FINAL_EXPECTATION_MATCHED chứng minh được gì và không chứng minh được gì?

## 13. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành 1–6</summary>

**Bài 1**

1. Kỳ vọng BP_GM_Archive, vì map có override và ca đã loại các nguồn chọn khác.
2. Scenario báo SETUP_CONFIG_MISMATCH và trả về, không gửi lượt vào mode không khớp oracle.
3. Vẫn mismatch: oracle là tập điều kiện, không chỉ class. Target runtime 2 khác expected 3.
4. Class path thực tế xác định lớp; snapshot rule ID/target/budget cho biết bộ dữ liệu đã chụp. Kết hợp chúng mới tách đúng lớp nhưng sai defaults khỏi sai Blueprint.

**Bài 2**

| Bước | Trạm | Result | Phase | Dấu | Lượt |
|---|---|---|---|---:|---:|
| 1 | A | StampRecorded | Active | 1 | 1 |
| 2 | B | StampRecorded | Active | 2 | 2 |
| 3 | B | Duplicate | Active | 2 | 3 |
| 4 | C | Completed | Succeeded | 3 | 4 |

Dấu thứ ba ở lượt thứ tư đạt điều kiện hoàn thành. Thuật toán đã công bố ưu tiên hoàn thành trong chính yêu cầu ấy. Nếu xét hết lượt trước thì bước 4 trả AttemptsExhausted và Failed; đây là đổi chính sách xử lý biên, không phải chỉ rút ngắn mã. Các bước trước chưa chạm ngân sách nên không đổi theo riêng sự đảo thứ tự này.

**Bài 3**

| Bước | Trạm | Result | Dấu | Lượt | Phase |
|---|---|---|---:|---:|---|
| 1 | None | InvalidStation | 0 | 0 | Active |
| 2 | A | StampRecorded | 1 | 1 | Active |
| 3 | X | InvalidStation | 1 | 1 | Active |
| 4 | A | Duplicate | 1 | 2 | Active |
| 5 | B | Completed | 2 | 3 | Succeeded |

Oracle cuối là stamps 2, attempts 3, phase Succeeded. Không có bước AttemptsExhausted. Chỉ trạm hợp lệ trong Active mới đi qua câu tăng số lượt; hai yêu cầu sai không tiêu, nên chiều dài sequence không phải số lượt.

**Bài 4**

Ngưỡng 3 vượt số ID trạm khác nhau là 2. Thêm ngân sách không tạo thêm trạm nên 20 lượt vẫn không giải quyết. InvalidConfiguration là lỗi trước gameplay, còn Failed cần một bộ luật hợp lệ đã chạy tới điều kiện thất bại.

Hai cách ví dụ: giữ A/B, giảm ngưỡng xuống 2 và ngân sách 5; hoặc thêm C, giữ ngưỡng 3 và ngân sách 5. RuleSetId Mini vẫn không rỗng và danh sách phải không trùng. Không được thêm một phần tử A lặp rồi cho rằng số trạm đã thành ba.

**Bài 5**

Một thứ tự hợp lý:

1. Ghi asset map được dùng và map runtime từ log, bảo đảm đúng phiên/World; chưa kết luận dữ liệu editor đã được tải.
2. Ghi cách khởi chạy cùng options, tìm tùy chọn chọn mode nếu có; chưa kết luận từ riêng cửa sổ World Settings rằng URL không can thiệp.
3. Mở đúng asset Archive, xác nhận override, compile Blueprint liên quan và lưu map; chưa sửa thuật toán.
4. Kiểm tra project default cùng cấu hình nâng cao nếu thực tế chúng được dùng; giữ một ca nền chỉ có hai nguồn chọn đơn giản.
5. Mở phiên mới rồi đối chiếu class path và snapshot trước chuỗi; chỉ khi class đúng mà dữ liệu sai mới khoanh vào defaults/validation, chỉ khi setup đúng mới phân tích STEP.

Có thể đổi thứ tự vài bước nếu đã có bằng chứng về cách chạy, nhưng không được vừa sửa nguồn chọn vừa đổi oracle để che lỗi.

**Bài 6**

Widget đang yêu cầu instance authority ở client, rồi tự tạo một đối tượng không phải GameMode được World chọn. Đối tượng đó không trở thành nguồn luật hợp lệ của server và không khôi phục tiến độ thực.

Hướng thiết kế là server giữ quyền quyết định; dữ liệu chung có đường đồng bộ qua chủ thể thích hợp như GameState, còn Widget chỉ đọc dữ liệu trình bày ở client theo hợp đồng. Yêu cầu hành động đi qua đường gameplay có quyền phù hợp và validation ở authority. Single-player không tách hai vai trò như client/server riêng nên không đủ chứng minh thiết kế mạng, ownership hay thứ tự đồng bộ.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra 1–10</summary>

1. Không. Đó là oracle của bộ thử; nguồn chọn mode nằm ở cấu hình World/khởi chạy mà engine xử lý.
2. Hai Blueprint cùng kế thừa một lớp nền, nên cùng qua cast. Cần xem lớp thực và dữ liệu cấu hình.
3. Không. Mốc này sớm; fixture chỉ xử lý dữ liệu riêng, không dựa vào sự sẵn sàng của UI/Actor khác.
4. Không trong thiết kế này. Lớp nền tham gia chuỗi bắt đầu gameplay của Actor; khởi tạo dữ liệu riêng không thay trách nhiệm đó.
5. Không. Unknown station bị chặn trước khi tăng; yêu cầu sau terminal cũng không tiêu lượt.
6. Không. Chúng mô tả API/reflection của hàm hoặc property, không cấp cơ chế nhân bản instance GameMode.
7. Override tác động lựa chọn lớp của map; ExpectedModeClass chỉ so với kết quả đã được engine chọn.
8. Một bên là điều kiện cấu hình, một bên là tiến độ của một lượt; gộp lại khiến không còn biết đạt ngưỡng nào hoặc đã thu được bao nhiêu.
9. Không. Mẫu khóa gameplay riêng và báo lỗi; nó cố ý không tuyên bố chính sách hủy tải map của engine.
10. Nó xác nhận ba giá trị cuối khớp oracle đã nhập trong lần chạy đó. Nó không kiểm tra mọi STEP, mọi cấu hình, runtime mạng, đóng gói hay tính đúng học thuật của toàn sản phẩm.

</details>

## 14. Checklist nghiệm thu và hồ sơ chứng cứ

Trước khi đánh giá hành vi, ghi:

- Phiên bản engine đầy đủ và target/configuration thực tế.
- Module, tên class C++, đường dẫn hai Blueprint và hai map.
- Defaults đã lưu, override từng map, cách khởi chạy và options có ảnh hưởng.
- Instance Scenario, sequence và oracle dùng cho ca.
- Log thực, chênh lệch so với kỳ vọng và bước dừng đầu tiên nếu chưa đủ điều kiện.

Bảng này là kế hoạch thu bằng chứng, **chưa có kết quả chạy**:

| Cổng | Tiêu chí | Bằng chứng hiện có |
|---|---|---|
| Build/UHT | Bốn tệp được xử lý với macro/dependency đúng | NOT RUN |
| Chọn mode | Garden theo default; Archive theo override, class runtime khớp | NOT RUN |
| Defaults | Ba trường cấu hình và whitelist đúng bộ luật | NOT RUN |
| Chuỗi nền | Từng STEP của hai map khớp bảng riêng | NOT RUN |
| Biên và từ chối | Trùng, trạm sai, terminal và hết ngân sách giữ đúng hợp đồng | NOT RUN |
| Cấu hình lỗi | Từ chối danh sách trùng hoặc ngưỡng không thể đạt trước khi nhận chuỗi | NOT RUN |
| Chạy lại | Phiên mới bắt đầu 0 dấu/0 lượt; không dùng log hay mode cũ | NOT RUN |

- [ ] Tôi chỉ ra được nơi chọn GameMode và nơi chỉ chứa oracle.
- [ ] Tôi xác nhận hai Blueprint cùng parent nhưng khác defaults cần thiết.
- [ ] Tôi đã lưu Blueprint, map và cấu hình dự án trước ca chạy.
- [ ] Tôi ghi class path thực tế, không chỉ kết quả cast.
- [ ] Tôi không dùng dữ liệu GameMode authority như thể có sẵn trong Widget client.
- [ ] Tôi tách ngưỡng cấu hình khỏi tiến độ của instance.
- [ ] Tôi giải thích được vì sao trạm lặp tiêu lượt còn trạm sai không tiêu.
- [ ] Tôi kiểm tra trường hợp vừa hoàn thành vừa chạm ngân sách.
- [ ] Tôi bắt đầu mỗi ca bằng phiên mới và chỉ có một Scenario gửi chuỗi.
- [ ] Tôi giữ InvalidConfiguration khác Failed và khác lỗi oracle setup.
- [ ] Tôi đối chiếu từng STEP, không chỉ dòng tổng kết cuối.
- [ ] Tôi giữ NOT RUN cho build/runtime hoặc nền tảng chưa có bằng chứng.
- [ ] Tôi không suy kết quả của ca local thành chứng nhận multiplayer hay packaged build.

## 15. Tài liệu tham khảo chính thức

1. [Setting Up a Game Mode — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/setting-up-a-game-mode-in-unreal-engine?application_version=5.6): vị trí thiết lập Blueprint, mặc định dự án và override của map.
2. [Game Mode and Game State — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): phân vai luật, trạng thái chung và các mốc framework.
3. [AGameModeBase — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase?application_version=5.5): instance authority, cách chọn lớp và hợp đồng lớp nền. Trang tham khảo chọn 5.5, không chứng minh mã đã build trên 5.6.
4. [AGameModeBase::InitGame — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/InitGame?application_version=5.5): chữ ký override và vị trí sớm của khởi tạo.
5. [AGameModeBase::StartPlay — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase/StartPlay?application_version=5.5): vai trò bắt đầu gameplay; đối chiếu header của engine đang dùng trước khi tích hợp.
6. [UWorld::GetAuthGameMode — API Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/GetAuthGameMode?application_version=5.5): cách lấy instance authority và khả năng null trên client. Trang API ghim 5.5; đối chiếu header engine đang dùng, không coi liên kết này là bằng chứng compile 5.6.
7. [Project Settings: Maps & Modes](https://dev.epicgames.com/documentation/unreal-engine/project-section-of-the-unreal-engine-project-settings?lang=en-US): phân biệt map khởi động, mode mặc định, prefix, alias và dedicated-server default. Trang không ghim phiên bản hiện hiển thị UE 5.9; dùng để tra ý nghĩa trường, đối chiếu giao diện engine thực tế trước khi thao tác.
8. [AGameMode — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameMode?application_version=5.5): tham khảo khi nhu cầu chuyển từ bộ luật đơn giản sang cơ chế match của engine.

Tên map, mã và bảng dữ kiện là fixture gốc. Tài liệu engine không thay bằng chứng build/chạy trong project cụ thể.
