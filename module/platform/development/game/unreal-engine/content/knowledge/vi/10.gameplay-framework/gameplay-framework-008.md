# Tổ chức quá trình bắt đầu, tạm dừng, hoàn thành và khởi động lại lượt chơi

> **Trọng tâm bài học:** Một lượt chơi là một hợp đồng trạng thái, không phải một tập nút Start, Pause và Retry độc lập. **Nguyên tắc cốt lõi:** Xác định lệnh nào còn được chấp nhận, đồng hồ nào đang chạy và callback nào còn thuộc đúng lượt trước khi thay đổi tiến độ.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Vẽ một bảng chuyển trạng thái có điều kiện, tác dụng phụ và kết quả từ chối rõ ràng.
2. Phân biệt tạm dừng nghiệp vụ của một lượt với tạm dừng mô phỏng World.
3. Dùng deadline của lượt làm nguồn thời gian, thay vì trừ một giây cho mỗi callback timer.
4. Giữ callback của một lịch cũ không được kết thúc lượt vừa khởi động lại.
5. Tách hoàn thành, hết giờ, lỗi thiết lập và rời màn chơi thành những kết quả khác nhau.
6. Lập hồ sơ kiểm chứng riêng cho số học của mô hình và hành vi thực của Unreal Engine.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Gameplay Framework** của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Sản phẩm xuyên suốt là một câu đố trong triển lãm ảo: khách xác nhận ba biểu tượng trước khi hết thời gian. Không có giao dịch tiền, phần thưởng lưu lâu dài, chiến đấu hoặc điều khiển thiết bị ngoài trò chơi.

**Phạm vi hiện thực:** một World gameplay, chạy standalone một người, GameMode là nơi duy nhất sửa lượt. Bài không triển khai RPC, replication tới remote client, SaveGame, seamless travel, khôi phục sau process crash hoặc lịch tính theo giờ thực. Việc nói rõ giới hạn này tránh biến một ví dụ local thành lời hứa về phiên nhiều người.

**Mức xác minh:** bộ mã dưới đây là thiết kế và source để người học tích hợp. Chưa có bản build, lần chạy PIE hoặc thử nghiệm đóng gói được thực hiện cho bài này. Các giá trị và log mô tả là **kỳ vọng cần đối chiếu**, không phải kết quả quan sát.

## 2. Ba vòng đời không nên gộp làm một

World đã BeginPlay không có nghĩa câu đố đã bắt đầu. World vẫn có thể chạy khi lượt Ready, Paused hoặc Completed.

Epic phân biệt `AGameModeBase` với `AGameMode` có cơ chế match state. Mẫu kế thừa GameModeBase và định nghĩa **lượt triển lãm riêng**, không thay thế state machine match của engine. GameMode ra quyết định; dữ liệu cho remote client cần thiết kế công bố như GameState, chưa có trong mẫu local này. [Game Mode and Game State — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6)

**Business pause** của bài khóa nhận biểu tượng, giữ mask, chụp số giây còn lại và bỏ lịch deadline, nhưng World tiếp tục chạy. Nó khác `UGameplayStatics::SetGamePaused` điều khiển paused state của game. Mẫu không gọi world pause; đường input/UI khi World paused cũng cần kiểm chứng riêng. [UGameplayStatics API — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Kismet/UGameplayStatics?application_version=5.5)

Mẫu chọn `UWorld::GetTimeSeconds`: đồng hồ game dừng khi game paused và chịu dilation. Không diễn giải 30 giây game thành bảo đảm 30 giây ngoài đời. [UWorld::GetTimeSeconds — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/GetTimeSeconds?application_version=5.5)

| Trạng thái | Nhận glyph? | Đồng hồ của lượt |
|---|---|---|
| Running bình thường | Có qua validation | Deadline trừ thời gian game |
| Business Paused | Không | Giá trị còn lại đóng băng |
| World bị hệ khác pause, lượt vẫn Running | Không dùng làm ca nền | GetTimeSeconds dừng, enum không tự đổi |
| Completed | Không | Giữ giá trị lúc kết thúc |

## 3. Hợp đồng câu đố ba biểu tượng

### 3.1. Dữ kiện và định danh

- Ba mã là `SUN`, `LEAF` và `WAVE`; mỗi mã chỉ được nhận một lần.
- Mask lần lượt dùng bit 1, 2, 4; đủ ba là mask7.
- Thời lượng mặc định **30 giây game**, miền cấu hình hữu hạn **1–600 giây**.
- Nếu `Now >= Deadline` thì Expired; ở đúng hạn không nhận bit cuối.
- Restart bỏ lượt hiện tại và mở lượt sạch, không giữ cùng ID.
- Closed khóa session; cần instance GameMode mới để mở session mới.

Mã `FName` là định danh biểu tượng, không phải mật khẩu phân biệt hoa thường: `sun` so sánh như cùng định danh `SUN`.

`RoundId` tăng khi mở lượt, chặn lệnh của caller cũ. `ScheduleSerial` tăng mỗi lần arm timer, chặn lịch trước pause/resume dù vẫn cùng lượt. Giá trị 0 nghĩa không hoạt động; không reset hai counter theo mask. Hết miền số thì từ chối cấp mới, không wrap.

### 3.2. Bảng trạng thái và chuyển

| Nguồn | Lệnh/sự kiện | Điều kiện | Đích/tác dụng |
|---|---|---|---|
| Ready | StartRound | Context/config hợp lệ, còn ID/lịch | Running; cấp ID, mask0, deadline |
| Running | SubmitGlyph | Đúng ID, còn hạn, mã hợp lệ/chưa có | Thêm bit; đủ ba → Completed |
| Running | PauseRound | Đúng ID, chưa hết hạn | Paused; chụp remaining, clear lịch |
| Paused | ResumeRound | Đúng ID, còn thời gian/lịch | Running; deadline/serial mới |
| Running | Callback | Đúng ID/serial | Expired khi tới hạn; nếu sớm thì arm lại |
| Running/Paused/Completed/Expired | RestartRound | Đúng ID, config hợp lệ | Running lượt mới, bỏ mask cũ |
| Session đang mở | CloseRoundSession | Đúng context | Closed, clear lịch |
| Bất kỳ | EndPlay | Kết thúc gameplay | Closed, khóa lệnh và clear lịch |
| Đang arm | Không tạo được lịch hợp lệ | Lỗi kỹ thuật | Faulted, không giả tiếp tục chạy |

Ready có Id0 và chưa mở lượt. Completed giữ mask7 và cho restart; Expired giữ tiến độ trước hạn, remaining0. Faulted là lỗi hợp đồng kỹ thuật, không phải thua gameplay. Mẫu không recovery Faulted; dừng nghiệm thu và mở phiên thử mới.

### 3.3. Bất biến

1. Chỉ GameMode sửa Phase/mask; getter không đổi gameplay.
2. Callback cần đúng **lượt, lịch và Phase**.
3. Paused và terminal không có active schedule của fixture.
4. Glyph sai/trùng trước hạn không đổi tiến độ.
5. Mỗi lệnh nhận tiến độ tự xét deadline, không chờ timer.
6. Restart thành công phải tăng ID và làm mask0.
7. Completed không tự gọi Start; màn kết quả tồn tại tới hành động tiếp theo.
8. Cleanup gameplay không là cam kết phục hồi sau crash.

## 4. Deadline là dữ liệu, timer là chuông báo

Trừ một giây mỗi callback là đếm lần gọi, không đo thời gian game đã qua. Thiết kế của bài dùng:

```text
Mở/resume: Deadline = Now + Remaining
Running:   DisplayRemaining = max(0, Deadline - Now)
Pause:     StoredRemaining = max(0, Deadline - Now); bỏ lịch
Resume:    Deadline mới = Now mới + StoredRemaining; lịch mới
```

Ví dụ **số học, không phải log**: Start ở 100 với 30 giây → deadline130; pause108 → còn22; resume145 → deadline167. Glyph cuối ở166,8 có thể hoàn thành còn0,2; trong ca độc lập tới đúng167 thì Expired. Bấm bàn phím ở số “30” trên UI không chứng minh Now bằng deadline: số hiển thị có thể bị làm tròn.

Epic cung cấp timer handle để clear, pause/resume, thay lịch và truy vấn; các thao tác Gameplay Timers thuộc game thread. Bài chọn **clear và arm mới**, không trộn với PauseTimer trong cùng chính sách. Nếu chỉ pause handle mà vẫn dùng deadline cũ khi World chạy, UI sẽ sai. [Gameplay Timers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6)

```mermaid
flowchart TD
    A["Ready"] -->|"Start hợp lệ"| B["Lượt mới, mask 0"]
    B --> C["Running và deadline"]
    C -->|"Submit"| D{"Đúng lượt, còn hạn?"}
    D -->|"Không"| E["Từ chối hoặc Expired"]
    D -->|"Có"| F{"Mã hợp lệ, chưa nhận?"}
    F -->|"Có"| G["Thêm bit"]
    G -->|"Đủ ba"| H["Completed, clear lịch"]
    G -->|"Chưa đủ"| C
    C -->|"Pause"| I["Chụp remaining, clear lịch"]
    I --> J["Paused"]
    J -->|"Resume"| K["Deadline và serial mới"]
    K --> C
    C -->|"Callback"| L{"Đúng lượt và serial?"}
    L -->|"Có, tới hạn"| M["Expired, clear lịch"]
    L -->|"Không"| N["Bỏ callback"]
    H -->|"Restart"| B
    M -->|"Restart"| B
    J -->|"Restart"| B
    C -->|"Restart"| B
    C -->|"Đóng hoặc EndPlay"| O["Closed"]
    J -->|"Đóng hoặc EndPlay"| O
```

Sơ đồ chỉ tóm tắt đường chính; bảng và source quy định thêm lỗi config, Faulted và giới hạn counter.

## 5. Sản phẩm mẫu: lượt giải đố ba biểu tượng

Ca đầu-cuối dùng `SUN`, `LEAF`, `WAVE`, thời lượng 30 giây game và một GameMode trong World standalone. Bộ sản phẩm gồm hai tệp hoàn chỉnh ở mục 6–7, mode/controller Blueprint, map và driver ở mục 8 cùng hồ sơ riêng cho từng ca F01–F14; không coi source và cấu hình dự kiến là asset đã được tạo hoặc binary đã build.

Dùng project UE5 có module C++ minh họa `GalleryFlow`, macro `GALLERYFLOW_API`. Nếu module thực khác, thay đúng export macro. Hai tệp:

```text
Source/GalleryFlow/Public/GalleryRoundFlowMode.h
Source/GalleryFlow/Private/GalleryRoundFlowMode.cpp
```

Dependency cơ bản: `Core`, `CoreUObject`, `Engine`. Driver Blueprint/map ở mục8 do người học tạo, chưa phải asset đã có. API đối chiếu nhánh Epic5.5, hướng dẫn Gameplay Framework/Timers ghim5.6; cần kiểm tra header engine thực trước khi build.

Ca nền chạy standalone một người, game thread, không world pause/time dilation ngoài fixture, không graph khác sửa Phase/mask hoặc kết thúc lượt. Chưa có RPC, persistence hay reset toàn World. Đóng PIE là hết instance này.

## 6. Header đầy đủ

### 6.1. GalleryRoundFlowMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "TimerManager.h"
#include "GalleryRoundFlowMode.generated.h"

class UWorld;

UENUM(BlueprintType)
enum class EGalleryRoundPhase : uint8
{
    Ready,
    Running,
    Paused,
    Completed,
    Expired,
    Faulted,
    Closed
};

USTRUCT(BlueprintType)
struct GALLERYFLOW_API FGalleryRoundSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    EGalleryRoundPhase Phase = EGalleryRoundPhase::Ready;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    int32 AcceptedMask = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    int32 AcceptedCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    float RemainingSeconds = 0.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    bool bDeadlineReached = false;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery|Round")
    FString LastReason;
};

UCLASS()
class GALLERYFLOW_API AGalleryRoundFlowMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryRoundFlowMode();

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool StartRound(FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool RestartRound(int32 ExpectedRoundId, FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool PauseRound(int32 ExpectedRoundId, FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool ResumeRound(int32 ExpectedRoundId, FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool SubmitGlyph(
        int32 ExpectedRoundId,
        FName Glyph,
        FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Round")
    bool CloseRoundSession(FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery|Round")
    FGalleryRoundSnapshot ReadRound() const;

protected:
    virtual void BeginPlay() override;

    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly,
        Category = "Gallery|Round",
        meta = (ClampMin = "1.0", ClampMax = "600.0"))
    float ConfiguredDurationSeconds = 30.0f;

private:
    bool CheckContext(FString& OutError) const;

    bool CheckExpectedRound(
        int32 ExpectedRoundId,
        FString& OutError) const;

    bool ValidateNewRound(FString& OutError) const;

    bool BeginFreshRound(UWorld& World, FString& OutError);

    bool ArmDeadline(UWorld& World);

    void ClearSchedule();

    void OnDeadline(
        int32 ExpectedRoundId,
        int32 ExpectedScheduleSerial);

    bool ExpireIfDue(double Now);

    void Finish(
        EGalleryRoundPhase TerminalPhase,
        const FString& Reason,
        double Now);

    static int32 BitForGlyph(FName Glyph);

    EGalleryRoundPhase Phase = EGalleryRoundPhase::Ready;

    int32 RoundId = 0;
    int32 AcceptedMask = 0;

    int32 LastIssuedScheduleSerial = 0;
    int32 ActiveScheduleSerial = 0;

    double RoundDurationSeconds = 0.0;
    double StoredRemainingSeconds = 0.0;
    double DeadlineSeconds = 0.0;

    FString LastReason = TEXT("NOT_STARTED");

    FTimerHandle DeadlineTimer;

    bool bReadyForCommands = false;
    bool bEndingPlay = false;
};
```

Các trường của máy trạng thái là private native, không được graph tùy ý ghi. Snapshot là bản sao giá trị để trình bày. Việc không gắn `UPROPERTY` cho các số và enum nội bộ không tạo vấn đề giữ UObject ở đây: chúng không chứa tham chiếu UObject cần GC truy vết.

`BlueprintAuthorityOnly` biểu đạt ý định của API Blueprint, nhưng không thay cho kiểm tra authority trong C++. Bài vẫn kiểm tra context ở mỗi đường ghi.

### 6.2. Cách đọc dữ liệu thời gian trong header

Ba trường double phục vụ ba thời điểm khác nhau:

- `RoundDurationSeconds` là cấu hình đã chấp nhận cho **lượt đang có**, không đổi theo sửa defaults về sau.
- `StoredRemainingSeconds` là giá trị đóng băng khi paused hoặc terminal.
- `DeadlineSeconds` chỉ có ý nghĩa khi Running.

Đừng sửa code để getter luôn trả `StoredRemainingSeconds`. Khi Running, trường đó không được trừ theo từng frame; dữ liệu trình bày phải lấy từ deadline.

## 7. Implementation đầy đủ

### 7.1. Khởi tạo, context và cấp lượt

```cpp
#include "GalleryRoundFlowMode.h"

#include "Engine/World.h"

AGalleryRoundFlowMode::AGalleryRoundFlowMode()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AGalleryRoundFlowMode::BeginPlay()
{
    Super::BeginPlay();

    bEndingPlay = false;
    bReadyForCommands = true;
    LastReason = TEXT("READY");
}

bool AGalleryRoundFlowMode::CheckContext(
    FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    if (bEndingPlay || !bReadyForCommands)
    {
        OutError = TEXT("SESSION_NOT_READY");
        return false;
    }

    if (!HasAuthority())
    {
        OutError = TEXT("AUTHORITY_REQUIRED");
        return false;
    }

    if (GetWorld() == nullptr)
    {
        OutError = TEXT("WORLD_UNAVAILABLE");
        return false;
    }

    return true;
}

bool AGalleryRoundFlowMode::CheckExpectedRound(
    int32 ExpectedRoundId,
    FString& OutError) const
{
    if (ExpectedRoundId <= 0 || ExpectedRoundId != RoundId)
    {
        OutError = TEXT("STALE_OR_WRONG_ROUND");
        return false;
    }

    return true;
}

bool AGalleryRoundFlowMode::ValidateNewRound(
    FString& OutError) const
{
    if (!FMath::IsFinite(ConfiguredDurationSeconds)
        || ConfiguredDurationSeconds < 1.0f
        || ConfiguredDurationSeconds > 600.0f)
    {
        OutError = TEXT("INVALID_DURATION");
        return false;
    }

    if (RoundId == MAX_int32)
    {
        OutError = TEXT("ROUND_ID_EXHAUSTED");
        return false;
    }

    if (LastIssuedScheduleSerial == MAX_int32)
    {
        OutError = TEXT("SCHEDULE_ID_EXHAUSTED");
        return false;
    }

    return true;
}

bool AGalleryRoundFlowMode::StartRound(FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (Phase != EGalleryRoundPhase::Ready)
    {
        OutError = TEXT("START_REQUIRES_READY");
        return false;
    }

    if (!ValidateNewRound(OutError))
    {
        return false;
    }

    return BeginFreshRound(*GetWorld(), OutError);
}

bool AGalleryRoundFlowMode::RestartRound(
    int32 ExpectedRoundId,
    FString& OutError)
{
    if (!CheckContext(OutError)
        || !CheckExpectedRound(ExpectedRoundId, OutError))
    {
        return false;
    }

    const bool bCanRestart =
        Phase == EGalleryRoundPhase::Running
        || Phase == EGalleryRoundPhase::Paused
        || Phase == EGalleryRoundPhase::Completed
        || Phase == EGalleryRoundPhase::Expired;

    if (!bCanRestart)
    {
        OutError = TEXT("RESTART_NOT_ALLOWED");
        return false;
    }

    // Validate before discarding the existing round.
    if (!ValidateNewRound(OutError))
    {
        return false;
    }

    return BeginFreshRound(*GetWorld(), OutError);
}

bool AGalleryRoundFlowMode::BeginFreshRound(
    UWorld& World,
    FString& OutError)
{
    // Invalidate ownership of the old timer before resetting data.
    ClearSchedule();

    ++RoundId;
    AcceptedMask = 0;
    RoundDurationSeconds =
        static_cast<double>(ConfiguredDurationSeconds);
    StoredRemainingSeconds = RoundDurationSeconds;
    DeadlineSeconds =
        static_cast<double>(World.GetTimeSeconds())
        + RoundDurationSeconds;

    Phase = EGalleryRoundPhase::Running;
    LastReason = TEXT("ROUND_STARTED");

    if (!ArmDeadline(World))
    {
        Finish(
            EGalleryRoundPhase::Faulted,
            TEXT("DEADLINE_ARM_FAILED"),
            static_cast<double>(World.GetTimeSeconds()));

        OutError = TEXT("DEADLINE_ARM_FAILED");
        return false;
    }

    return true;
}
```

`ValidateNewRound` chạy trước khi bỏ lượt cũ, nên duration không hợp lệ không vô tình xóa lượt đang paused. Tuy nhiên, thất bại **sau** khi bắt đầu cấp lượt, như không arm được lịch, đã đi qua thay đổi RoundId và chuyển sang Faulted. Đừng viết một quy tắc chung “mọi false đều giữ nguyên toàn bộ trạng thái”.

Mẫu không cung cấp reset Faulted về Ready. Đây là lựa chọn bảo thủ của fixture: lỗi hạ tầng cần dừng nghiệm thu, ghi lại rồi mở một phiên thử mới. Sản phẩm thật có thể có recovery, nhưng cần một hợp đồng riêng cho dữ liệu đã bị bỏ.

### 7.2. Quản lý lịch và callback có thế hệ

```cpp
void AGalleryRoundFlowMode::ClearSchedule()
{
    // A callback with an old payload loses permission first.
    ActiveScheduleSerial = 0;

    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(DeadlineTimer);
    }

    DeadlineTimer.Invalidate();
}

bool AGalleryRoundFlowMode::ArmDeadline(UWorld& World)
{
    const double Now =
        static_cast<double>(World.GetTimeSeconds());
    const double Delay = DeadlineSeconds - Now;

    if (Phase != EGalleryRoundPhase::Running
        || Delay <= 0.0
        || LastIssuedScheduleSerial == MAX_int32)
    {
        return false;
    }

    ClearSchedule();

    const int32 NewSerial = ++LastIssuedScheduleSerial;
    ActiveScheduleSerial = NewSerial;

    FTimerDelegate Callback = FTimerDelegate::CreateUObject(
        this,
        &AGalleryRoundFlowMode::OnDeadline,
        RoundId,
        NewSerial);

    // Positive delay even when a float conversion is very small.
    const float DelaySeconds = FMath::Max(
        0.001f,
        static_cast<float>(Delay));

    FTimerManager& Timers = World.GetTimerManager();

    Timers.SetTimer(
        DeadlineTimer,
        Callback,
        DelaySeconds,
        false,
        DelaySeconds);

    if (!Timers.TimerExists(DeadlineTimer))
    {
        ActiveScheduleSerial = 0;
        DeadlineTimer.Invalidate();
        return false;
    }

    return true;
}

void AGalleryRoundFlowMode::OnDeadline(
    int32 ExpectedRoundId,
    int32 ExpectedScheduleSerial)
{
    if (!IsInGameThread()
        || bEndingPlay
        || !bReadyForCommands
        || !HasAuthority()
        || Phase != EGalleryRoundPhase::Running
        || ExpectedRoundId != RoundId
        || ExpectedScheduleSerial == 0
        || ExpectedScheduleSerial != ActiveScheduleSerial)
    {
        return;
    }

    UWorld* World = GetWorld();
    if (World == nullptr)
    {
        return;
    }

    const double Now =
        static_cast<double>(World->GetTimeSeconds());

    if (ExpireIfDue(Now))
    {
        return;
    }

    // Float timer delay may wake us before the double deadline.
    // Re-evaluate instead of declaring an early timeout.
    if (!ArmDeadline(*World))
    {
        Finish(
            EGalleryRoundPhase::Faulted,
            TEXT("DEADLINE_REARM_FAILED"),
            Now);
    }
}

bool AGalleryRoundFlowMode::ExpireIfDue(double Now)
{
    if (Phase == EGalleryRoundPhase::Running
        && Now >= DeadlineSeconds)
    {
        Finish(
            EGalleryRoundPhase::Expired,
            TEXT("TIME_EXPIRED"),
            Now);

        return true;
    }

    return false;
}

void AGalleryRoundFlowMode::Finish(
    EGalleryRoundPhase TerminalPhase,
    const FString& Reason,
    double Now)
{
    if (Phase == EGalleryRoundPhase::Running)
    {
        StoredRemainingSeconds = FMath::Clamp(
            DeadlineSeconds - Now,
            0.0,
            RoundDurationSeconds);
    }

    if (TerminalPhase == EGalleryRoundPhase::Expired)
    {
        StoredRemainingSeconds = 0.0;
    }

    Phase = TerminalPhase;
    LastReason = Reason;

    ClearSchedule();
    DeadlineSeconds = 0.0;
}
```

Đây là `FTimerManager` của module Engine trong `TimerManager.h`, không phải kiểu `TTimerManager` của module EventLoop có tên gần giống. API `TimerExists` chỉ trả lời lịch theo handle có tồn tại hay không; nó không chứng nhận logic deadline của câu đố đúng. [FTimerManager::TimerExists — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/FTimerManager/TimerExists?application_version=5.5)

Chữ ký `SetTimer` dùng handle/delegate/rate/loop cần đối chiếu overload của engine đang cài. Không sửa sang một API có cùng tên nhưng module/header khác chỉ để hết lỗi tìm kiếm. [FTimerManager::SetTimer — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FTimerManager/SetTimer/6?application_version=5.5)

Callback mang **bản sao** hai ID ở lúc bind. Nếu đọc RoundId hiện hành bên trong lambda rồi coi đó là ID đã chụp, guard sẽ trở thành phép tự so sánh luôn đúng. Payload chính là phần tạo ra ý nghĩa của phép kiểm tra.

Mốc delay 0,001 giây chỉ giữ tham số timer dương khi chuyển double sang float. Nó không là dung sai cho luật: `SubmitGlyph` vẫn xét `Now >= Deadline` và từ chối. Không gọi 0,001 là “thời gian thưởng”.

### 7.3. Pause, resume và ghi nhận biểu tượng

```cpp
bool AGalleryRoundFlowMode::PauseRound(
    int32 ExpectedRoundId,
    FString& OutError)
{
    if (!CheckContext(OutError)
        || !CheckExpectedRound(ExpectedRoundId, OutError))
    {
        return false;
    }

    if (Phase != EGalleryRoundPhase::Running)
    {
        OutError = TEXT("PAUSE_REQUIRES_RUNNING");
        return false;
    }

    const double Now =
        static_cast<double>(GetWorld()->GetTimeSeconds());

    if (ExpireIfDue(Now))
    {
        OutError = TEXT("TIME_EXPIRED");
        return false;
    }

    StoredRemainingSeconds = FMath::Clamp(
        DeadlineSeconds - Now,
        0.0,
        RoundDurationSeconds);

    Phase = EGalleryRoundPhase::Paused;
    LastReason = TEXT("BUSINESS_PAUSED");

    ClearSchedule();
    DeadlineSeconds = 0.0;

    return true;
}

bool AGalleryRoundFlowMode::ResumeRound(
    int32 ExpectedRoundId,
    FString& OutError)
{
    if (!CheckContext(OutError)
        || !CheckExpectedRound(ExpectedRoundId, OutError))
    {
        return false;
    }

    if (Phase != EGalleryRoundPhase::Paused)
    {
        OutError = TEXT("RESUME_REQUIRES_PAUSED");
        return false;
    }

    if (StoredRemainingSeconds <= 0.0)
    {
        OutError = TEXT("NO_REMAINING_TIME");
        return false;
    }

    if (LastIssuedScheduleSerial == MAX_int32)
    {
        OutError = TEXT("SCHEDULE_ID_EXHAUSTED");
        return false;
    }

    UWorld& World = *GetWorld();
    const double Now =
        static_cast<double>(World.GetTimeSeconds());

    DeadlineSeconds = Now + StoredRemainingSeconds;
    Phase = EGalleryRoundPhase::Running;
    LastReason = TEXT("RESUMED");

    if (!ArmDeadline(World))
    {
        Finish(
            EGalleryRoundPhase::Faulted,
            TEXT("DEADLINE_ARM_FAILED"),
            Now);

        OutError = TEXT("DEADLINE_ARM_FAILED");
        return false;
    }

    return true;
}

int32 AGalleryRoundFlowMode::BitForGlyph(FName Glyph)
{
    static const FName Sun(TEXT("SUN"));
    static const FName Leaf(TEXT("LEAF"));
    static const FName Wave(TEXT("WAVE"));

    if (Glyph == Sun)
    {
        return 1;
    }

    if (Glyph == Leaf)
    {
        return 2;
    }

    if (Glyph == Wave)
    {
        return 4;
    }

    return 0;
}

bool AGalleryRoundFlowMode::SubmitGlyph(
    int32 ExpectedRoundId,
    FName Glyph,
    FString& OutError)
{
    if (!CheckContext(OutError)
        || !CheckExpectedRound(ExpectedRoundId, OutError))
    {
        return false;
    }

    if (Phase != EGalleryRoundPhase::Running)
    {
        OutError = TEXT("SUBMIT_REQUIRES_RUNNING");
        return false;
    }

    const double Now =
        static_cast<double>(GetWorld()->GetTimeSeconds());

    // Deadline wins at equality, regardless of timer callback order.
    if (ExpireIfDue(Now))
    {
        OutError = TEXT("TIME_EXPIRED");
        return false;
    }

    const int32 Bit = BitForGlyph(Glyph);

    if (Bit == 0)
    {
        OutError = TEXT("UNKNOWN_GLYPH");
        return false;
    }

    if ((AcceptedMask & Bit) != 0)
    {
        OutError = TEXT("DUPLICATE_GLYPH");
        return false;
    }

    AcceptedMask |= Bit;
    LastReason = TEXT("GLYPH_ACCEPTED");

    if (AcceptedMask == 7)
    {
        Finish(
            EGalleryRoundPhase::Completed,
            TEXT("ALL_GLYPHS"),
            Now);
    }

    return true;
}
```

Pause giữ nguyên RoundId vì cùng một lượt được tiếp tục. Resume đổi schedule vì một deadline mới vừa được dựng. Một request glyph từ UI của lượt cũ bị chặn dù tên biểu tượng vẫn là SUN.

Một request glyph sai hoặc trùng đến **sau hạn** nhận TIME_EXPIRED, không nhận UNKNOWN_GLYPH hoặc DUPLICATE_GLYPH. Đây là thứ tự hợp đồng, không phải API tự chọn ngẫu nhiên. Trước hạn, cùng request ấy không đổi tiến độ; sau hạn, việc xét thời gian hợp lệ có thể kết thúc lượt.

### 7.4. Snapshot và kết thúc session

```cpp
FGalleryRoundSnapshot AGalleryRoundFlowMode::ReadRound() const
{
    FGalleryRoundSnapshot Result;

    Result.RoundId = RoundId;
    Result.Phase = Phase;
    Result.AcceptedMask = AcceptedMask;

    Result.AcceptedCount =
        ((AcceptedMask & 1) != 0 ? 1 : 0)
        + ((AcceptedMask & 2) != 0 ? 1 : 0)
        + ((AcceptedMask & 4) != 0 ? 1 : 0);

    double Remaining = StoredRemainingSeconds;

    if (Phase == EGalleryRoundPhase::Running)
    {
        if (const UWorld* World = GetWorld())
        {
            Remaining = FMath::Clamp(
                DeadlineSeconds
                    - static_cast<double>(World->GetTimeSeconds()),
                0.0,
                RoundDurationSeconds);
        }
        else
        {
            Remaining = 0.0;
        }
    }

    Result.RemainingSeconds =
        static_cast<float>(Remaining);

    Result.bDeadlineReached =
        Phase == EGalleryRoundPhase::Running
        && Remaining <= 0.0;

    Result.LastReason = LastReason;

    return Result;
}

bool AGalleryRoundFlowMode::CloseRoundSession(
    FString& OutError)
{
    if (!CheckContext(OutError))
    {
        return false;
    }

    if (Phase == EGalleryRoundPhase::Closed)
    {
        return true;
    }

    Finish(
        EGalleryRoundPhase::Closed,
        TEXT("SESSION_CLOSED"),
        static_cast<double>(GetWorld()->GetTimeSeconds()));

    return true;
}

void AGalleryRoundFlowMode::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    bReadyForCommands = false;

    const double Now = GetWorld() != nullptr
        ? static_cast<double>(GetWorld()->GetTimeSeconds())
        : 0.0;

    Finish(
        EGalleryRoundPhase::Closed,
        TEXT("END_PLAY"),
        Now);

    Super::EndPlay(EndPlayReason);
}
```

`ReadRound` phải được gọi trong ngữ cảnh game thread của fixture. `const` không biến một getter truy cập World thành hàm thread-safe. Nó chỉ nói hàm không sửa state của instance theo hợp đồng này.

Getter cố ý không gọi `ExpireIfDue`. Có thể có một khoảng giữa deadline và callback mà snapshot là Running, remaining 0, `bDeadlineReached=true`. UI có thể trình bày “đang chờ xác nhận kết quả”, nhưng không tự cấp hoàn thành hay tự sửa Phase. Lệnh ghi tiếp theo vẫn bị từ chối theo deadline.

`AActor::EndPlay` là điểm kết thúc gameplay khi Actor được gỡ khỏi level; mẫu khóa lệnh và dọn lịch trước khi gọi `Super`. Điều này không phụ thuộc việc bộ nhớ Actor đã được GC thu hồi. [AActor::EndPlay — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/EndPlay?application_version=5.5)

Nếu World đã không còn ở lúc cleanup, code vẫn vô hiệu active serial và handle cục bộ. Không dùng khả năng phòng vệ ấy làm lý do cố giữ và gọi GameMode của World cũ sau travel.

## 8. Tích hợp Blueprint và đường điều khiển

### 8.1. Asset và setup

Sau khi build/UHT chấp nhận source thực tế:

1. Tạo `BP_GalleryFlowMode` từ AGalleryRoundFlowMode, duration30.
2. Tạo `BP_GalleryFlowController` từ PlayerController, đặt làm Player Controller Class của mode.
3. Tạo map `L_GalleryRoundFlow`; đặt PlayerStart nếu Pawn của project cần.
4. Chọn đúng mode trong GameMode Override của map; compile/lưu asset.
5. Chạy standalone một người, không world pause/time dilation.

Không kéo thả GameMode Actor vào level. Cast sai thì kiểm tra map/runtime class, không sửa luật để né setup.

### 8.2. Driver trên controller

Tạo hàm `PrintRoundSnapshot`: Get Game Mode → cast GalleryRoundFlowMode → ReadRound → Break struct → Format Text → Print String/Output Log. In đủ Id, Phase, mask, count, remaining, DeadlineReached, LastReason. Cast lỗi thì in MODE_UNAVAILABLE rồi dừng.

| Phím | Hành động |
|---|---|
| N | StartRound; in bool/error và snapshot |
| 1/2/3 | ReadRound lấy ID → SubmitGlyph SUN/LEAF/WAVE; in kết quả |
| P | ReadRound; Paused thì ResumeRound, còn lại thử PauseRound |
| R | ReadRound lấy ID → RestartRound |
| O | Chỉ in snapshot |
| X | CloseRoundSession |
| M | Lưu RoundId hiện tại vào biến SavedRoundId |
| T | Submit SUN với **SavedRoundId**, không refresh ID |

Đây là Keyboard Event local trong PlayerController; nếu project dùng Enhanced Input thì nối hành động tương đương và xác nhận event được nhận. Không chồng hai đường nhập. Bấm N sau khi phiên đã sẵn sàng, không tự Start trong BeginPlay của controller; gọi sớm có thể trả SESSION_NOT_READY.

Mỗi lời gọi có bool phải in cả OutError; chạy hết graph không chứng minh yêu cầu được nhận. M→R→T phải giữ ID cũ để thử stale, không âm thầm đổi sang ID mới.

### 8.3. Khi thêm UI

Widget chỉ gửi ý định và đọc snapshot, không sửa Phase/mask. Disable button không thay validation. Hộp xác nhận restart phải gắn với ID lúc mở; xác nhận cũ không được tự bỏ lượt mới. Sau travel lấy context hiện tại, bỏ tham chiếu World cũ. Driver không là RPC và không chứng minh remote multiplayer.

## 9. Vì sao chọn thiết kế này?

1. **Một nơi ghi, snapshot giá trị:** controller/UI không cầm quyền sửa mask. Đổi lại, snapshot cũ không tự cập nhật; caller phải đọc theo vòng đời.
2. **Deadline thay đếm callback:** timer là chuông xét lại, request cũng tự xét hạn. Đổi lại, clock game chịu pause/dilation; muốn expiry theo thời gian thực phải đổi hợp đồng.
3. **Hai thế hệ:** RoundId chặn lệnh caller cũ; serial chặn lịch cũ trong cùng lượt sau resume. Payload phải chụp ID lúc bind, không đọc ID hiện hành rồi tự so sánh.
4. **Không callback tùy biến giữa commit:** source không broadcast UI giữa thêm bit và kết thúc. Thêm event có thể tái nhập restart; cần review state/ID sau điểm đó, không giữ nguyên lập luận cũ.
5. **Reset có phạm vi:** RestartRound chỉ bỏ dữ liệu câu đố, không respawn Pawn, reset camera hay Actor khác. API RestartGame của AGameMode mặc định gắn với travel; không phải thao tác tương đương. [AGameMode API — UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameMode?application_version=5.5)

Delegate UObject hỗ trợ ranh giới đối tượng; payload hỗ trợ định danh lần xử lý. Hai việc không thay validation nghiệp vụ. [Delegates and Lambda Functions](https://dev.epicgames.com/documentation/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?lang=en-US)

**Ngoại lệ:** sai ID/config trước commit không đổi tiến độ; TIME_EXPIRED có thể chuyển Running→Expired; arm thất bại sau cấp lượt chuyển Faulted. Vì vậy false không luôn đồng nghĩa state bất biến. Không có phục hồi lỗi cấp phát fatal hoặc crash trong fixture.

### 9.1. Bàn giao ca mẫu và nhánh dừng

Một vòng sử dụng có thể nối F05–F07: mở lượt, nhận SUN trước hạn, pause, thử LEAF khi đang pause, resume rồi nhận LEAF/WAVE khi còn hạn. Đầu ra cần đối chiếu là cùng RoundId qua pause/resume, mask giữ 1 trong lúc paused, remaining đóng băng và cuối cùng Completed/mask7. Đây không phải ca F10: restart phải cấp ID mới, còn phép thử stale phải thật sự gửi SavedRoundId cũ. Mỗi ca có đầu vào, log bool/error và snapshot riêng, không dùng ảnh kết quả của vòng trước để điền vòng sau.

Năm quyết định ở mục 9 tạo thành một hợp đồng: snapshot tách quyền đọc khỏi ghi; deadline tách luật khỏi tần suất timer; hai ID tách lượt khỏi lịch; không broadcast giữa commit giữ lập luận đồng bộ; reset có phạm vi tránh sửa World ngoài ý định. Chúng có đánh đổi cần giữ cùng nhau. Thêm đồng hồ thực, sự kiện UI tái nhập hoặc respawn vào RestartRound là thay đặc tả, không phải một tùy chọn trình bày vô hại.

**Ngoại lệ trước và sau thay đổi:** Restart với cấu hình sai bị từ chối trước ClearSchedule, nên lượt cũ còn nguyên theo các trường của hợp đồng. Nếu đã cấp lượt mới nhưng arm thất bại, RoundId và mask đã đổi rồi Phase thành Faulted; mẫu không khôi phục lượt cũ. Resume hết serial bị từ chối khi vẫn Paused, khác với lỗi arm sau khi chuyển Running. Giữ nhánh lỗi đầu tiên cùng snapshot thực, không retry mù hoặc tự sửa counter để biến kết quả false thành thành công.

**Phạm vi không được suy rộng từ guard:** CheckContext kiểm tra game thread, readiness, authority và World khác null; nó không kiểm tra NetMode để tự khóa mọi môi trường ngoài Standalone. Vì vậy, người tích hợp phải giữ setup standalone một người của bài, không coi HasAuthority là chứng nhận đã hỗ trợ listen server hay dedicated server. Khi cần mạng phải thiết kế công bố state và quyền gửi riêng.

Tất cả các đường trên mới được mô tả bằng source và oracle, **chưa có chứng cứ runtime**. Nếu UHT/build chưa đạt, dừng trước PIE; nếu input không tới driver, chưa có ca kiểm thử luật. Nếu chưa tạo được giao thoa callback cũ, ghi chưa đủ điều kiện thay vì chèn chờ ngẫu nhiên rồi báo đã chứng minh race.

## 10. Ma trận kiểm chứng và chứng cứ

### 10.1. Ca chức năng

Các ca độc lập bắt đầu từ phiên/lượt được chỉ rõ; không cộng dồn dữ kiện giữa các hàng.

| Mã | Setup/thao tác | Expected |
|---|---|---|
| F01 | Map mới, O | Ready/Id0/mask0/count0 |
| F02 | N→1→2→3 trước hạn | Mask1→3→7, Completed |
| F03 | N→1→1 trước hạn | DUPLICATE_GLYPH, mask1 |
| F04 | N, gửi MOON trước hạn | UNKNOWN_GLYPH, mask0 |
| F05 | N→1→P, đợi rồi O | Paused/mask1, remaining đóng băng |
| F06 | Tiếp F05, bấm2 | SUBMIT_REQUIRES_RUNNING, mask1 |
| F07 | Tiếp F05, P resume rồi2/3 còn hạn | Cùng ID, Completed |
| F08 | N, chờ quá hạn, O sau callback | Expired/mask0/remaining0 |
| F09 | Running/mask3, R | ID tăng, Running/mask0 |
| F10 | N→M→R→T | STALE_OR_WRONG_ROUND, mask mới0 |
| F11 | Completed, bấm1 | SUBMIT_REQUIRES_RUNNING, không đổi |
| F12 | Paused, R | Lượt mới Running, bỏ pause/mask cũ |
| F13 | X rồi N/R | Closed, không mở lại session |
| F14 | Ready/Id0, Restart Expected0 | STALE_OR_WRONG_ROUND |

### 10.2. Biên và giới hạn phép thử

Bấm tay không chứng minh chính xác equality tại deadline. Muốn kiểm tra số học dùng clock điều khiển được trong test riêng; không tăng tải hay thêm vòng lặp nặng để ép callback trễ.

Snapshot Running/0 có thể xuất hiện trước callback; chỉ báo đã thấy nếu có snapshot thực. Callback lịch cũ cần review payload/guard hoặc harness riêng; source không mở OnDeadline cho UI gọi giả. Không tạo được điều kiện giao thoa phải ghi “chưa đủ điều kiện”, khác với FAIL.

Duration0/âm/NaN/>600 bị từ chối; metadata editor không thay runtime validation. Nhánh MAX_int32 kiểm tra miền số, không cần chạy hàng tỷ lượt. Test seam riêng phải được ghi rõ, không thêm backdoor đặt counter ở graph.

Restart với config sai phải giữ lượt trước. Arm lỗi sau cấp lượt phải Faulted. World pause/time dilation là nhóm thử mở rộng, không trộn baseline.

### 10.3. Hồ sơ chưa chạy

Bàn giao hai tệp, mode/controller Blueprint, map và từng ca; hiện tất cả **NOT RUN**.

| Cổng | Bằng chứng phải thu | Hiện có |
|---|---|---|
| Tích hợp | Engine patch/build, target, module/macro, log UHT/compiler | NOT RUN |
| Setup | Map, runtime class, standalone một người | NOT RUN |
| Luật | Bool/error/snapshot từng bước glyph, duplicate, terminal | NOT RUN |
| Pause | Trước pause, đang pause, sau resume và clock đã dùng | NOT RUN |
| Restart | ID trước/sau, mask mới, request mang SavedRoundId cũ | NOT RUN |
| Thời gian | Lượt sạch, điều kiện thời gian và snapshot expiry | NOT RUN |
| Teardown | EndPlay và lịch fixture đã dọn, không gọi object cũ | NOT RUN |

Build lỗi thì dừng runtime; input không tới thì sửa driver trước. Một screenshot Completed không thay toàn bộ hồ sơ. Mẫu ghi chép, chưa phải quan sát:

```json
{
  "caseId": "F10",
  "enginePatchBuild": null,
  "map": "L_GalleryRoundFlow",
  "steps": ["Start", "SaveRoundId", "Restart", "SubmitWithSavedId"],
  "expected": "stale request rejected; new mask unchanged",
  "observed": null,
  "status": "NOT RUN"
}
```

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|
| Pause đổi nhãn nhưng vẫn nhận SUN | Chỉ UI bị khóa, API không kiểm tra Phase | Giữ validation tại SubmitGlyph; thử gọi API khi nút bị ẩn |
| Remaining giảm trong business pause | UI vẫn lấy deadline cũ trừ Now | Chụp remaining, bỏ deadline khi paused; getter dùng dữ liệu đóng băng |
| Resume xong hết giờ theo lịch trước pause | Lịch cũ chưa được vô hiệu hoặc thiếu serial | Clear lịch và đổi serial; callback phải đối chiếu cả lượt lẫn lịch |
| Restart giữ một phần mask | Reset theo từng nút UI, không có điểm dựng lượt sạch | Tập trung reset trong BeginFreshRound; kiểm tra mask/count sau R |
| SUN từ hộp thoại cũ được tính vào lượt mới | Caller thay ID cũ bằng ID hiện hành trước gửi | Gắn thao tác với ID lúc hình thành ý định; giữ nhánh stale từ chối |
| Trừ một giây mỗi callback làm lượt dài thêm | Đo số callback thay vì thời gian | Dùng deadline và kiểm tra Now ở mọi đường nhận tiến độ |
| Hết hạn nhưng vẫn nhận bit cuối | Chỉ timer mới được phép kiểm tra giờ | Submit/Pause tự reconcile trước khi nhận thao tác |
| Mọi false bị UI hiểu là state giữ nguyên | TIME_EXPIRED và arm lỗi có tác dụng khác lỗi validation | Đọc snapshot sau kết quả nếu cần, phân loại error của hợp đồng |
| Gọi SetTimer với delay 0 để “gọi ngay” | Nhầm tham số không dương với lịch có hiệu lực | Kiểm tra điều kiện trước arm; không dùng 0 để diễn đạt hết giờ |
| Dùng world pause rồi không bấm resume được | Đường input/tick không phục vụ khi mô phỏng dừng | Tách thử business pause; world pause cần luồng resume riêng |
| Getter sửa Phase dẫn tới hành vi phụ thuộc số lần UI đọc | Trộn query với chuyển trạng thái | Getter chỉ trình bày; timer và lệnh ghi xác nhận expiry |
| Clear cả TimerManager của nơi khác | Cleanup vượt ownership của fixture | Giữ đúng một handle deadline và clear đúng handle ấy |
| Kế thừa GameModeBase nhưng gọi match-state như đã có sẵn | Trộn state của engine với enum của ứng dụng | Chọn mô hình rõ; không giả enum custom tự gọi engine match hooks |
| Gọi RestartGame để xóa ba bit | Nhầm reset lượt với travel/reload | Dùng reset dữ liệu nếu đó là phạm vi; travel phải kiểm chứng vòng đời khác |
| Dùng GameMode của World cũ sau chuyển map | Lưu tham chiếu vượt vòng đời level | Bỏ đường truy cập cũ ở teardown; lấy context của phiên mới |
| Thêm event vào giữa commit mà không review | Callback tái nhập có thể restart ngay trong thao tác cũ | Hoàn tất chuyển nguyên khối hoặc thiết kế lại guard sau event |

Đừng sửa một lỗi bằng cách che chứng cứ: không tăng duration chỉ vì callback trễ, không đổi mask kỳ vọng khi duplicate được nhận và không tự đổi SavedRoundId để ca stale luôn “thành công”.

## 12. Bài thực hành độc lập

Các bài dưới đây không phải yêu cầu chép lại nguyên fixture. Hãy tự lập kết quả trước khi mở phần đáp án.

### Bài 1. Một lượt có hai lần pause

Mô hình có thời lượng 40 giây game, Start tại Now=200. Pause lần một ở 211, resume ở 250. Pause lần hai ở 257, resume ở 300. Chưa có biểu tượng nào.

1. Tính remaining tại từng lần pause và deadline sau từng lần resume.
2. Ở 321,5, biểu tượng thứ ba đến sau hai biểu tượng hợp lệ trước đó. Kết quả là gì?
3. Trong một ca độc lập, biểu tượng thứ ba đến đúng 322. Kết quả là gì?

Không dùng giây chờ ngoài đời thay cho Now của đề.

### Bài 2. Phân loại kết quả từ chối

Với thời lượng còn đủ:

- A: Ready/Id0 nhận RestartRound với Expected0.
- B: Running/Id5/mask1 nhận SUN với Expected5.
- C: Paused/Id5/mask1 nhận LEAF với Expected5.
- D: Running/Id6/mask0 nhận SUN với Expected5.
- E: Running/Id6/mask0 nhận MOON với Expected6.

Nêu bool/error và mask sau từng ca độc lập. Sau đó xét ca F: Running/Id6/mask3, Now đúng deadline, nhận WAVE với Expected6. F khác các ca trước ở tác dụng phụ nào?

### Bài 3. Một guard chưa đủ

Một bản sửa chỉ giữ RoundId trong callback, bỏ ScheduleSerial. Lượt 12 pause rồi resume, không restart. Deadline trước pause không còn là deadline hiện hành.

1. Vì sao RoundId không chứng minh callback còn đúng lịch?
2. Nếu callback vẫn so Now với deadline hiện hành thì có nhất thiết làm thua sớm ngay không?
3. Vì sao vẫn nên loại callback không còn quyền thay vì dựa vào “có lẽ nó kiểm tra lại đúng”?

Đừng đồng nhất lỗi thiết kế về quyền xử lý với khẳng định một bug cụ thể chắc chắn xảy ra trong mọi lần chạy.

### Bài 4. Snapshot Running với 0 giây

UI đọc snapshot có RoundId8, Phase Running, remaining0 và DeadlineReached=true. Chưa có callback timer xác nhận Expired.

1. UI có nên sửa enum hoặc gửi một lệnh tự nhận thắng không?
2. Lệnh SubmitGlyph đúng Id tới ngay lúc đó được xử lý thế nào?
3. Cần ghi gì để báo đã quan sát được hiện tượng này trong một phiên Unreal thực?

### Bài 5. Hai nghĩa của pause

Một trò chơi có bảng hướng dẫn cho phép nhân vật nền tiếp tục hoạt ảnh nhưng đóng băng thời gian câu đố. Người khác đề nghị dùng SetGamePaused cho toàn World vì “nhanh hơn”.

Chọn chính sách phù hợp với yêu cầu, nêu ít nhất ba điều phải kiểm tra. Nếu đặc tả đổi thành cần ngừng toàn bộ mô phỏng, hãy nêu hai nhóm kiểm chứng bổ sung mà fixture hiện tại chưa cung cấp.

### Bài 6. Một báo cáo nghiệm thu quá rộng

Báo cáo ghi:

> “Bấm N rồi 1, 2, 3 thấy Completed nên đã kiểm thử pause, restart, callback cũ, multiplayer và đóng gói.”

Chỉ ra các kết luận chưa có bằng chứng. Viết lại một kết luận ngắn đúng phạm vi và chọn hai ca tiếp theo có dữ kiện, thao tác, expected rõ ràng.

Đây là bài đánh giá chứng cứ, không phải đề nghị thực thi UE hoặc tự công bố kết quả thử.

## 13. Câu hỏi tự kiểm tra

1. Vì sao World đã BeginPlay mà RoundId vẫn có thể là 0?
2. Completed và Closed khác nhau thế nào về khả năng restart?
3. Mẫu dùng đồng hồ gì; có bảo đảm 30 giây ngoài đời không?
4. Vì sao pause timer mà không sửa deadline có thể làm UI sai?
5. Vì sao RoundId và ScheduleSerial không reset theo mask?
6. Ở đúng deadline, glyph cuối hay expiry thắng?
7. Một getter BlueprintPure có phải mặc nhiên thread-safe không?
8. Tại sao một request trả false vẫn có thể làm Phase chuyển Expired?
9. Có thể coi RestartRound tương đương RestartGame không?
10. Source có guard và bảng oracle có đủ để ghi runtime PASS không?

## 14. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành độc lập</summary>

**Bài 1.**

- Deadline ban đầu là 240. Pause ở 211 còn 29.
- Resume ở 250 tạo deadline 279.
- Pause ở 257 còn 22.
- Resume ở 300 tạo deadline 322.
- Ở 321,5, nếu hai biểu tượng trước hợp lệ và glyph cuối chưa trùng, lượt Completed, remaining khoảng 0,5 giây game.
- Ở đúng 322 trong ca độc lập, Now >= Deadline nên Expired; bit cuối không được nhận.

Khoảng 211–250 và 257–300 không bị trừ vào thời gian câu đố vì đó là business pause. Không cộng hai lượt kết thúc ở 321,5 và 322 thành một ca.

**Bài 2.**

- A: false, STALE_OR_WRONG_ROUND; Ready, mask0. API yêu cầu một lượt dương đang được nhận diện trước khi xét quyền restart. Dùng Start cho Ready.
- B: false, DUPLICATE_GLYPH; Running, mask1. SUN không tạo điểm lần hai.
- C: false, SUBMIT_REQUIRES_RUNNING; Paused, mask1. Lượt còn tồn tại nhưng không có quyền nhận tiến độ.
- D: false, STALE_OR_WRONG_ROUND; lượt6 mask0. SUN của caller thuộc lượt5 không được chuyển sang lượt6.
- E: false, UNKNOWN_GLYPH; Running, mask0. Mã không nằm trong tập ba biểu tượng.
- F: false, TIME_EXPIRED; Phase Expired, mask3, remaining0. Validation thời gian xác nhận sự kiện đã đến, nên kết quả false không bảo đảm toàn bộ state bất biến.

Các ca A–E giả định trước hạn và context hợp lệ. Bỏ giả định đó thì thứ tự guard có thể chọn error khác.

**Bài 3.**

1. Pause/resume tiếp tục cùng lượt nên ID12 không đổi, trong khi lịch đã được thay. RoundId chỉ phân biệt lượt, không phân biệt lần arm.
2. Không nhất thiết. Nếu callback cũ dùng deadline mới và kiểm tra thời gian đúng, nó có thể chỉ gây xét/rearm thừa thay vì kết thúc sớm ngay. Phải phân tích code cụ thể, không suy một hậu quả chắc chắn từ riêng việc bỏ serial.
3. Quyền xử lý nên được xác định trực tiếp. Callback cũ có thể tiêu serial, thay handle hoặc làm logic phụ sau này chạy ngoài ý định. Guard serial loại cả sự phụ thuộc vào hành vi tình cờ của phần còn lại và làm review ownership rõ hơn.

Trong source hiện tại, callback sai serial return trước mọi thay đổi. Đây là kết luận đọc code; để báo đã thử runtime cần một harness và chứng cứ của ca tương ứng.

**Bài 4.**

1. Không. UI có thể thể hiện hết khoảng thời gian dự kiến hoặc chờ xác nhận, nhưng không có quyền tự cấp kết quả.
2. Nếu vẫn Running và đúng lượt/context, SubmitGlyph kiểm tra Now trước glyph, gọi ExpireIfDue rồi trả TIME_EXPIRED. Nếu callback đã đổi sang Expired trước đó, nhánh state trả SUBMIT_REQUIRES_RUNNING; cả hai đều không nhận bit. Error cụ thể phụ thuộc state tại lúc lời gọi bắt đầu.
3. Ghi phiên bản engine, map/mode, Now/deadline hoặc thông tin thời gian đủ liên hệ, snapshot thực và thứ tự callback/request. Không chỉ dùng một ảnh số 0 bị làm tròn, vì 0 hiển thị có thể vẫn là remaining dương rất nhỏ.

**Bài 5.**

Business pause phù hợp yêu cầu nhân vật nền còn hoạt ảnh. Cần kiểm tra API không nhận glyph, remaining đứng, lịch cũ bị vô hiệu và resume có deadline mới; việc World còn hoạt động là một điều kiện quan sát riêng.

Nếu phải ngừng mô phỏng World, cần thử đường input/UI có thể resume khi paused và hành vi của các hệ cần tiếp tục hoặc phải dừng. Đồng thời kiểm tra chính sách game time/time dilation cho deadline, không suy từ việc enum vẫn Paused. Fixture không tự cấu hình các hệ đó.

**Bài 6.**

Một lần N–1–2–3 chỉ có thể cung cấp chứng cứ của đường hoàn thành cơ bản trong môi trường đã ghi. Nó chưa thử pause/resume, hết giờ, restart, stale ID, callback cũ, remote replication, travel hay packaged output.

Kết luận đúng hơn: “Trong phiên standalone đã ghi, đường Start rồi nhận ba biểu tượng khác nhau trước hạn cho snapshot Completed/mask7. Các ca khác chưa chạy.” Nếu chưa lưu snapshot/log thì còn phải ghi rõ giới hạn chứng cứ đó.

Hai ca tiếp theo có thể là:

- N → SUN → pause → LEAF: expected Paused, false SUBMIT_REQUIRES_RUNNING, mask1; sau resume mới thử nhận tiếp.
- N → M lưu ID → R → T gửi SUN với ID đã lưu: expected false STALE_OR_WRONG_ROUND, mask lượt mới vẫn0.

Cả hai cần log thực của từng bước, không mượn kết quả N–1–2–3 để điền PASS.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Ready là trạng thái của ứng dụng sau khi engine đã khởi tạo gameplay; người dùng chưa mở câu đố thì không cần RoundId dương.
2. Completed cho phép RestartRound với đúng ID; Closed khóa session, cần instance mới thay vì reset ngầm.
3. World game time từ GetTimeSeconds; không bảo đảm thời gian thực vì chịu pause/time dilation và điều kiện clock của engine.
4. Timer đứng nhưng phép trừ deadline cũ với Now vẫn tiếp tục nếu World chạy. Nguồn thời gian trình bày và chính sách pause không còn thống nhất.
5. Hai counter chứng minh quyền của thông điệp/lịch. Reset về giá trị từng dùng có thể làm dữ liệu cũ trùng với thế hệ mới; mask là tiến độ nên có vòng đời khác.
6. Expiry thắng khi Now >= Deadline. Mẫu không cho thời gian thưởng dựa vào thứ tự timer callback.
7. Không. Getter vẫn truy cập World/state game thread; Pure không cung cấp cơ chế đồng bộ luồng.
8. Đường kiểm tra thời gian có thể xác nhận lượt đã hết hạn trước khi từ chối yêu cầu. Cần phân biệt lỗi trước commit với kết quả reconcile.
9. Không. Hàm của mẫu chỉ dựng lại dữ liệu câu đố; API RestartGame của AGameMode mặc định liên quan travel. Vòng đời object và phần World bị tác động khác nhau.
10. Không. Guard và oracle là thiết kế. PASS runtime phải có lần chạy, điều kiện và quan sát thực gắn với từng ca.

</details>

## 15. Checklist nghiệm thu và bàn giao

- [ ] Chỉ ra một nơi ghi Phase/mask và đường snapshot chỉ đọc.
- [ ] Giải thích vì sao Ready có thể tồn tại trong World đang chạy.
- [ ] Phân biệt game time, business pause và world pause của engine.
- [ ] Đối chiếu công thức deadline sau ít nhất hai lần pause/resume.
- [ ] Kiểm tra duplicate/unknown trước hạn không tăng tiến độ.
- [ ] Kiểm tra yêu cầu đến hạn không được hưởng lợi do callback timer chạy trễ.
- [ ] Rà cả RoundId và schedule serial trong payload/guard.
- [ ] Xác nhận restart cấp ID mới và mask0, không tái dùng ID cũ.
- [ ] Giữ ca stale-ID thực sự gửi ID cũ, không refresh ID ngay trước gửi.
- [ ] Phân loại false trước validation và false sau expiry/Faulted.
- [ ] Dọn đúng timer handle ở terminal/EndPlay, không clear lịch của bên khác.
- [ ] Không thêm callback tái nhập giữa commit mà bỏ qua review.
- [ ] Ghi rõ reset dữ liệu câu đố không phải respawn hoặc travel toàn map.
- [ ] Lưu chứng cứ theo từng ca, giữ NOT RUN cho ca chưa thực hiện.
- [ ] Không nhận remote multiplayer hoặc packaged output đã đạt nếu chưa triển khai/thử.
- [ ] Ghi phiên bản engine thực và đối chiếu header trước khi báo build thành công.

## 16. Tài liệu tham khảo chính thức

Các nguồn giải thích engine, không chứng nhận fixture đã build/chạy. Ví dụ, dữ kiện và bài tập là thiết kế học tập của bài.

1. [Game Mode and Game State — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): vai trò và match state.
2. [Gameplay Timers — UE5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-timers-in-unreal-engine?application_version=5.6): handle, pause/resume, game thread.
3. [GetTimeSeconds — API UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/GetTimeSeconds?application_version=5.5): clock game.
4. [SetTimer — API UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FTimerManager/SetTimer/6?application_version=5.5): overload nhận delegate.
5. [TimerExists — API UE5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/FTimerManager/TimerExists?application_version=5.5): truy vấn handle.
6. [Delegates and Lambda Functions](https://dev.epicgames.com/documentation/unreal-engine/delegates-and-lambda-functions-in-unreal-engine?lang=en-US): UObject binding và payload; trang không ghim phiên bản hiện hiển thị UE5.9.
7. [AGameMode — API UE5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameMode?application_version=5.5): match-state/RestartGame.

SetGamePaused và EndPlay được dẫn tại mục tương ứng. Khi đổi engine, đối chiếu header, build và các ca trước khi kết luận; không đổi oracle để che lỗi tích hợp.
