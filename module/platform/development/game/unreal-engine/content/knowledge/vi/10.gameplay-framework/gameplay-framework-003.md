# GameState và PlayerState trong việc biểu diễn trạng thái phiên chơi

> **Trọng tâm bài học:** Hai người chơi có thể nhìn cùng một lượt tham quan nhưng không có cùng số đóng góp. **Nguyên tắc cốt lõi:** Tách dữ kiện của phiên khỏi dữ kiện của từng người, giữ quyền ghi tại luật server và cho UI chờ phần chưa sẵn sàng thay vì ghép hai snapshot khác lượt.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Đặt pha, mục tiêu và tổng của lượt vào GameState; đặt đóng góp của từng người vào PlayerState.
2. Phân biệt bên quyết định dữ liệu với đối tượng phân phối dữ liệu.
3. Cài property replication và RepNotify cho hai snapshot có cùng mã lượt.
4. Phân biệt UI “chưa nhận dữ liệu cá nhân” với dữ liệu đã nhận có giá trị 0.
5. Thiết kế kiểm tra vào muộn mà không cần phát lại mọi sự kiện cũ.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Gameplay Framework**, module Unreal Engine với Blueprint và C++. Ví dụ là một triển lãm hợp tác: cả nhóm hoàn thành khi có ba đóng góp hợp lệ, không có chiến đấu hay tài sản thật.

**Mốc mã mẫu: UE 5.6. Chưa build, chạy PIE hoặc thử mạng.** Bảng kỳ vọng là oracle cần kiểm chứng. Trang API chỉ mở được nhánh 5.5 được ghi rõ; đối chiếu header engine cài đặt khi tích hợp.

Phạm vi: một World, nhiều lượt, cặp `AGameModeBase/AGameStateBase`; đầu vào do driver server gọi, chưa có client RPC. Dữ liệu PlayerState của ca là công khai. Không triển khai bot, spectator, travel, reconnect hoặc lưu bền. A/B là nhãn của lần thử, không phải identity tài khoản.

## 2. Bản đồ trách nhiệm

Hỏi ba câu với mỗi trường: **mô tả ai, ai quyết định, ai cần thấy?** Đừng chọn lớp chỉ vì Blueprint hiện tại dễ lấy nó.

| Dữ kiện | Nơi đặt trong ca |
| --- | --- |
| Mã lượt, pha, mục tiêu, tổng đã nhận | GameState: ngữ cảnh chung |
| Số được ghi nhận của A | PlayerState của A: dữ kiện cá nhân |
| Tab UI đang mở | Presentation cục bộ |
| Chấp nhận hay từ chối một lần ghi | GameMode: logic luật server |
| Các ID đã nhận của A trong lượt | Tập server-only của PlayerState A để chống trùng |

Epic phân biệt trạng thái chung qua GameState với dữ kiện người chơi qua PlayerState; instance GameMode chỉ có trên server. Client đọc các bản sao state để trình bày, không tìm instance luật server. [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6)

**Cá nhân không đồng nghĩa riêng tư.** PlayerState được replicate tới các client để chia sẻ thông tin người tham gia. [APlayerState, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerState?application_version=5.5) A có thể xem số công khai của B nhưng không được quyết định số đó. Không đặt token/email/bí mật vào property gửi rộng rồi chỉ ẩn Widget; yêu cầu riêng tư cần mô hình phân phối khác.

**Pawn không là hồ sơ lượt.** Nó có thể đổi hoặc tạm không tồn tại. Ca lấy người cục bộ từ owning PlayerController rồi lấy PlayerState; lấy dữ kiện chung từ GameState của đúng World. Không dùng `GetPlayerController(0)` hoặc phần tử đầu roster như identity toàn mạng.

## 3. State không phải lịch sử và không tới đồng thời

Server có thể đổi tổng `0→1→2→3` nhưng client chỉ quan sát `0→3`. Điều này vẫn phù hợp UI trạng thái hiện tại. Không dùng số lần OnRep để trao thưởng, đếm đóng góp hoặc phát lại một nhật ký. Property replication không bảo đảm báo mọi thay đổi trung gian. [Property Replication, UE 5.2](https://dev.epicgames.com/documentation/en-us/unreal-engine/property-replication-in-unreal-engine?application_version=5.2)

GameState và PlayerState là hai Actor. Ghi cả hai trong một hàm server không biến chúng thành giao dịch nguyên tử trên client:

| Dữ liệu cục bộ | Trình bày |
| --- | --- |
| Chưa có GameState | Chờ phiên |
| GameState lượt 2, chưa có PS | Hiện chung, chờ cá nhân |
| GameState lượt 2, PS lượt 1 | Không ghép số cá nhân cũ |
| Cả hai lượt 2, cá nhân 0 | Hiện 0 hợp lệ |

Mã lượt phát hiện **khác ngữ cảnh**, không làm truyền tin tức thì. Nhóm trường cùng ý nghĩa trong struct giúp đọc rõ invariant; không hứa nhiều Actor cập nhật đồng thời. Tài liệu execution order cảnh báo về thứ tự RepNotify của các biến khác nhau. [Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine)

Widget phải đọc ngay khi mở, chấp nhận chưa đủ dữ liệu rồi làm mới. Chỉ gắn callback tương lai có thể bỏ lỡ dữ liệu đã có trước lúc mở. Delay cố định cũng không chứng minh dữ liệu sẵn sàng. Ca dùng polling cục bộ nhẹ; bản event-driven vẫn cần đọc ban đầu, xử lý nguồn xuất hiện muộn và tháo đăng ký.

## 4. Hợp đồng GallerySession

- Mục tiêu chung: **3** đóng góp.
- Mỗi người tối đa **3** ID khác nhau mỗi lượt.
- Chỉ nhận `PANEL_A, PANEL_B, PANEL_C`.
- Inspecting dài **60 giây World server**; đủ mục tiêu hoặc hết hạn thì Reviewing.
- Trùng ID của cùng người trong lượt bị từ chối. A/PANEL_A và B/PANEL_A vẫn là hai đóng góp theo luật này.
- Lượt mới tăng RoundId và reset tổng/cá nhân. Người vào giữa lượt được khởi tạo cá nhân 0, không reset nhóm.
- `AcceptedTotal` là tổng **đã được server chấp nhận trong lượt**, kể cả của người đã rời. Nó không được định nghĩa bằng tổng các hàng roster hiện tại.

Readiness phải tách khỏi số:

```text
SharedReady=false: chờ phiên.
SharedReady=true, SelfReady=false: có phần chung, chờ cá nhân.
SharedReady=true, SelfReady=true, PersonalCount=0: số 0 đã xác nhận.
```

Nghiệm thu: các máy hội tụ về cùng lượt/pha/tổng; A được nhận 2, B được nhận 1 thì tổng 3 Reviewing; lần trùng và lệnh sau kết thúc không tăng. Người vào muộn đọc state hiện hành. UI không ghép lượt cũ, không tự kết thúc theo countdown client. Các tiêu chí này **chưa có bằng chứng chạy**.

## 5. Chuẩn bị project và cấu trúc mã

Dùng project C++ học tập tên `GallerySession`. Macro export tương ứng là `GALLERYSESSION_API`; nếu module của bạn có tên khác, đổi macro ở mọi lớp/struct. Đặt các tệp trong cùng module để các include tên ngắn khớp nhau.

```text
Source/GallerySession/
    GallerySession.Build.cs
    GallerySessionTypes.h
    GallerySessionGameState.h
    GallerySessionGameState.cpp
    GallerySessionPlayerState.h
    GallerySessionPlayerState.cpp
    GallerySessionGameMode.h
    GallerySessionGameMode.cpp
    GallerySessionViewLibrary.h
    GallerySessionViewLibrary.cpp
```

Trong `GallerySession.Build.cs` hiện có, dependency tối thiểu cho mã native này là:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Không thay toàn bộ Build.cs của project bằng một dòng này. Widget Blueprint dùng UMG trong Editor; mã native bên dưới không kế thừa `UUserWidget` nên không cần dependency UMG chỉ vì trả về struct để Blueprint đọc.

Header có reflection phải để `.generated.h` tương ứng ở cuối danh sách include. Không đặt các lớp này vào module khác rồi giữ nguyên macro và include như thể không có ranh giới module.

## 6. Sản phẩm mẫu: biểu diễn lượt triển lãm qua hai loại trạng thái

### 6.1. GallerySessionTypes.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GallerySessionTypes.generated.h"

UENUM(BlueprintType)
enum class EGalleryRoundPhase : uint8
{
    Waiting,
    Inspecting,
    Reviewing
};

USTRUCT(BlueprintType)
struct GALLERYSESSION_API FGalleryRoundSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    EGalleryRoundPhase Phase = EGalleryRoundPhase::Waiting;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 AcceptedTotal = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 Target = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    double DeadlineServerSeconds = 0.0;
};

USTRUCT(BlueprintType)
struct GALLERYSESSION_API FGalleryParticipantSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 CreditedPanels = 0;
};

USTRUCT(BlueprintType)
struct GALLERYSESSION_API FGallerySessionView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    bool bSharedReady = false;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    bool bSelfReady = false;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 AcceptedTotal = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 Target = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 PersonalCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    int32 ApproxSecondsRemaining = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    FString SharedText = TEXT("Waiting for session state");

    UPROPERTY(BlueprintReadOnly, Category = "Gallery")
    FString SelfText = TEXT("Waiting for your state");
};
```

Mã lượt 0 là **chưa khởi tạo lượt**, không phải lượt chơi đầu tiên. Lượt đầu tiên mang ID 1. Cặp boolean ở view làm ý nghĩa của số mặc định rõ ràng: `PersonalCount=0` chỉ được dùng khi `bSelfReady=true`.

Các bản snapshot là dữ liệu giá trị. Đọc một snapshot không cho caller quyền sửa property gốc. View là kết quả trình bày tại một thời điểm trên một máy, **không phải** một property khác được gửi lên server.

### 6.2. GallerySessionGameState.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameStateBase.h"
#include "GallerySessionTypes.h"
#include "GallerySessionGameState.generated.h"

class AGallerySessionGameMode;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(FGalleryRoundSnapshotChanged);

UCLASS()
class GALLERYSESSION_API AGallerySessionGameState
    : public AGameStateBase
{
    GENERATED_BODY()

public:
    AGallerySessionGameState();

    UFUNCTION(BlueprintPure, Category = "Gallery")
    FGalleryRoundSnapshot GetRoundSnapshot() const;

    UPROPERTY(BlueprintAssignable, Category = "Gallery")
    FGalleryRoundSnapshotChanged OnRoundSnapshotChanged;

    virtual void GetLifetimeReplicatedProps(
        TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    friend class AGallerySessionGameMode;

    UPROPERTY(ReplicatedUsing = OnRep_RoundSnapshot)
    FGalleryRoundSnapshot RoundSnapshot;

    UFUNCTION()
    void OnRep_RoundSnapshot();

    void PublishFromAuthority(const FGalleryRoundSnapshot& Next);
    void NotifyLocalObservers();
};
```

### 6.3. GallerySessionGameState.cpp

```cpp
#include "GallerySessionGameState.h"

#include "Net/UnrealNetwork.h"

AGallerySessionGameState::AGallerySessionGameState()
{
    bReplicates = true;
}

FGalleryRoundSnapshot
AGallerySessionGameState::GetRoundSnapshot() const
{
    return RoundSnapshot;
}

void AGallerySessionGameState::GetLifetimeReplicatedProps(
    TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AGallerySessionGameState, RoundSnapshot);
}

void AGallerySessionGameState::PublishFromAuthority(
    const FGalleryRoundSnapshot& Next)
{
    if (!HasAuthority())
    {
        return;
    }

    RoundSnapshot = Next;
    NotifyLocalObservers();
    ForceNetUpdate();
}

void AGallerySessionGameState::OnRep_RoundSnapshot()
{
    NotifyLocalObservers();
}

void AGallerySessionGameState::NotifyLocalObservers()
{
    OnRoundSnapshotChanged.Broadcast();
}
```

`ReplicatedUsing` khai báo callback nhận thay đổi trên client; property còn phải được đăng ký trong `GetLifetimeReplicatedProps`. Bộ mã dùng `DOREPLIFETIME` và gọi `Super`. Hướng dẫn property replication của Epic trình bày các bước này, đồng thời có phần phân biệt RepNotify trong C++ và Blueprint. [Replicate Actor Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6)

`NotifyLocalObservers` là thông báo **cục bộ**. Hàm server writer tự gọi nó để bên nghe trên listen server cũng được báo; không trông chờ một phép gán C++ thông thường tự chạy callback nhận replication cho chính server. `ForceNetUpdate` không phải xác nhận mọi client đã nhận xong hoặc bảo đảm một thời hạn hiển thị.

### 6.4. GallerySessionPlayerState.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/PlayerState.h"
#include "GallerySessionTypes.h"
#include "GallerySessionPlayerState.generated.h"

class AGallerySessionGameMode;

DECLARE_DYNAMIC_MULTICAST_DELEGATE(
    FGalleryParticipantSnapshotChanged);

UCLASS()
class GALLERYSESSION_API AGallerySessionPlayerState
    : public APlayerState
{
    GENERATED_BODY()

public:
    AGallerySessionPlayerState();

    UFUNCTION(BlueprintPure, Category = "Gallery")
    FGalleryParticipantSnapshot GetParticipantSnapshot() const;

    UPROPERTY(BlueprintAssignable, Category = "Gallery")
    FGalleryParticipantSnapshotChanged OnParticipantSnapshotChanged;

    virtual void GetLifetimeReplicatedProps(
        TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    friend class AGallerySessionGameMode;

    UPROPERTY(ReplicatedUsing = OnRep_ParticipantSnapshot)
    FGalleryParticipantSnapshot ParticipantSnapshot;

    // Server-only bookkeeping for the current round.
    TSet<FName> CreditedPanelIds;

    void InitializeRoundFromAuthority(int32 NewRoundId);
    bool CreditPanelFromAuthority(int32 ExpectedRoundId, FName PanelId);

    UFUNCTION()
    void OnRep_ParticipantSnapshot();

    void NotifyLocalObservers();
};
```

### 6.5. GallerySessionPlayerState.cpp

```cpp
#include "GallerySessionPlayerState.h"

#include "Net/UnrealNetwork.h"

AGallerySessionPlayerState::AGallerySessionPlayerState()
{
    bReplicates = true;
}

FGalleryParticipantSnapshot
AGallerySessionPlayerState::GetParticipantSnapshot() const
{
    return ParticipantSnapshot;
}

void AGallerySessionPlayerState::GetLifetimeReplicatedProps(
    TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(
        AGallerySessionPlayerState,
        ParticipantSnapshot);
}

void AGallerySessionPlayerState::InitializeRoundFromAuthority(
    int32 NewRoundId)
{
    if (!HasAuthority() || NewRoundId <= 0)
    {
        return;
    }

    CreditedPanelIds.Reset();
    ParticipantSnapshot.RoundId = NewRoundId;
    ParticipantSnapshot.CreditedPanels = 0;
    NotifyLocalObservers();
    ForceNetUpdate();
}

bool AGallerySessionPlayerState::CreditPanelFromAuthority(
    int32 ExpectedRoundId,
    FName PanelId)
{
    if (!HasAuthority()
        || ExpectedRoundId <= 0
        || ParticipantSnapshot.RoundId != ExpectedRoundId
        || PanelId.IsNone()
        || CreditedPanelIds.Contains(PanelId)
        || CreditedPanelIds.Num() >= 3)
    {
        return false;
    }

    CreditedPanelIds.Add(PanelId);
    ParticipantSnapshot.CreditedPanels = CreditedPanelIds.Num();
    NotifyLocalObservers();
    ForceNetUpdate();
    return true;
}

void AGallerySessionPlayerState::OnRep_ParticipantSnapshot()
{
    NotifyLocalObservers();
}

void AGallerySessionPlayerState::NotifyLocalObservers()
{
    OnParticipantSnapshotChanged.Broadcast();
}
```

`CreditedPanelIds` không chứa UObject nên không cần property để giữ tham chiếu GC. Nó cũng không được replicate trong ca này: server cần tập ID cho luật, client chỉ cần tổng đã được xác nhận.

Không có getter mutable hoặc Blueprint setter cho snapshot. `friend` giới hạn đường ghi C++ của fixture về GameMode; các hàm ghi vẫn kiểm tra authority. Đây là tổ chức mã, không phải một cơ chế bảo mật hoàn chỉnh cho một hệ thống có dữ liệu nhạy cảm.

## 7. Logic server tạo ra hai phần trạng thái

GameState và PlayerState không tự suy đoán luật từ giao diện. GameMode điều phối lần bắt đầu, validation và kết thúc lượt.

### 7.1. GallerySessionGameMode.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "TimerManager.h"
#include "GallerySessionGameMode.generated.h"

class AController;
class APlayerController;
class AGallerySessionGameState;
class AGallerySessionPlayerState;

UCLASS()
class GALLERYSESSION_API AGallerySessionGameMode
    : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGallerySessionGameMode();

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "Gallery")
    bool StartNewRound();

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly, Category = "Gallery")
    bool TryRecordPanel(AController* Participant, FName PanelId);

    virtual void PostLogin(APlayerController* NewPlayer) override;

protected:
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    FTimerHandle RoundDeadlineHandle;
    bool bApplyingCommand = false;

    AGallerySessionGameState* GetGalleryState() const;
    AGallerySessionPlayerState* ResolveCurrentParticipant(
        AController* Participant) const;

    bool IsAllowedPanel(FName PanelId) const;
    void FinishRound();
};
```

### 7.2. GallerySessionGameMode.cpp

```cpp
#include "GallerySessionGameMode.h"

#include "Engine/World.h"
#include "GameFramework/Controller.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/PlayerState.h"
#include "GallerySessionGameState.h"
#include "GallerySessionPlayerState.h"
#include "TimerManager.h"
#include "Templates/UnrealTemplate.h"

AGallerySessionGameMode::AGallerySessionGameMode()
{
    GameStateClass = AGallerySessionGameState::StaticClass();
    PlayerStateClass = AGallerySessionPlayerState::StaticClass();
}

AGallerySessionGameState*
AGallerySessionGameMode::GetGalleryState() const
{
    const UWorld* World = GetWorld();
    return World
        ? World->GetGameState<AGallerySessionGameState>()
        : nullptr;
}

AGallerySessionPlayerState*
AGallerySessionGameMode::ResolveCurrentParticipant(
    AController* Participant) const
{
    if (!IsValid(Participant)
        || Participant->GetWorld() != GetWorld())
    {
        return nullptr;
    }

    AGallerySessionGameState* GS = GetGalleryState();
    AGallerySessionPlayerState* PS =
        Participant->GetPlayerState<AGallerySessionPlayerState>();

    if (!IsValid(GS) || !IsValid(PS)
        || !GS->PlayerArray.Contains(PS))
    {
        return nullptr;
    }

    return PS;
}

bool AGallerySessionGameMode::IsAllowedPanel(FName PanelId) const
{
    return PanelId == FName(TEXT("PANEL_A"))
        || PanelId == FName(TEXT("PANEL_B"))
        || PanelId == FName(TEXT("PANEL_C"));
}

bool AGallerySessionGameMode::StartNewRound()
{
    if (!HasAuthority() || bApplyingCommand)
    {
        return false;
    }

    UWorld* World = GetWorld();
    AGallerySessionGameState* GS = GetGalleryState();
    if (!World || !IsValid(GS))
    {
        return false;
    }

    const FGalleryRoundSnapshot Current = GS->GetRoundSnapshot();
    if (Current.Phase == EGalleryRoundPhase::Inspecting
        || Current.RoundId == MAX_int32)
    {
        return false;
    }

    // Preflight before changing any player's current round.
    for (APlayerState* Entry : GS->PlayerArray)
    {
        if (!IsValid(Cast<AGallerySessionPlayerState>(Entry)))
        {
            return false;
        }
    }

    TGuardValue<bool> ApplyingGuard(bApplyingCommand, true);

    FGalleryRoundSnapshot Next;
    Next.RoundId = Current.RoundId + 1;
    Next.Phase = EGalleryRoundPhase::Inspecting;
    Next.AcceptedTotal = 0;
    Next.Target = 3;
    Next.DeadlineServerSeconds =
        GS->GetServerWorldTimeSeconds() + 60.0;

    World->GetTimerManager().ClearTimer(RoundDeadlineHandle);

    for (APlayerState* Entry : GS->PlayerArray)
    {
        AGallerySessionPlayerState* PS =
            CastChecked<AGallerySessionPlayerState>(Entry);
        PS->InitializeRoundFromAuthority(Next.RoundId);
    }

    GS->PublishFromAuthority(Next);

    World->GetTimerManager().SetTimer(
        RoundDeadlineHandle,
        this,
        &AGallerySessionGameMode::FinishRound,
        60.0f,
        false);

    return true;
}

bool AGallerySessionGameMode::TryRecordPanel(
    AController* Participant,
    FName PanelId)
{
    if (!HasAuthority() || bApplyingCommand
        || !IsAllowedPanel(PanelId))
    {
        return false;
    }

    AGallerySessionGameState* GS = GetGalleryState();
    AGallerySessionPlayerState* PS =
        ResolveCurrentParticipant(Participant);

    if (!IsValid(GS) || !IsValid(PS))
    {
        return false;
    }

    TGuardValue<bool> ApplyingGuard(bApplyingCommand, true);
    FGalleryRoundSnapshot Current = GS->GetRoundSnapshot();
    if (Current.RoundId <= 0
        || Current.Phase != EGalleryRoundPhase::Inspecting
        || Current.AcceptedTotal >= Current.Target)
    {
        return false;
    }

    if (GS->GetServerWorldTimeSeconds()
        >= Current.DeadlineServerSeconds)
    {
        FinishRound();
        return false;
    }

    if (!PS->CreditPanelFromAuthority(Current.RoundId, PanelId))
    {
        return false;
    }

    ++Current.AcceptedTotal;
    GS->PublishFromAuthority(Current);

    if (Current.AcceptedTotal >= Current.Target)
    {
        FinishRound();
    }

    return true;
}

void AGallerySessionGameMode::FinishRound()
{
    if (!HasAuthority())
    {
        return;
    }

    AGallerySessionGameState* GS = GetGalleryState();
    if (!IsValid(GS))
    {
        return;
    }

    FGalleryRoundSnapshot Current = GS->GetRoundSnapshot();
    if (Current.Phase != EGalleryRoundPhase::Inspecting)
    {
        return;
    }

    TGuardValue<bool> ApplyingGuard(bApplyingCommand, true);
    Current.Phase = EGalleryRoundPhase::Reviewing;
    GS->PublishFromAuthority(Current);

    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(RoundDeadlineHandle);
    }
}

void AGallerySessionGameMode::PostLogin(
    APlayerController* NewPlayer)
{
    Super::PostLogin(NewPlayer);

    AGallerySessionGameState* GS = GetGalleryState();
    AGallerySessionPlayerState* PS =
        ResolveCurrentParticipant(NewPlayer);

    if (!HasAuthority() || !IsValid(GS) || !IsValid(PS))
    {
        return;
    }

    const FGalleryRoundSnapshot Current = GS->GetRoundSnapshot();
    if (Current.RoundId > 0)
    {
        TGuardValue<bool> ApplyingGuard(bApplyingCommand, true);
        PS->InitializeRoundFromAuthority(Current.RoundId);
    }
}

void AGallerySessionGameMode::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    if (UWorld* World = GetWorld())
    {
        World->GetTimerManager().ClearTimer(RoundDeadlineHandle);
    }

    Super::EndPlay(EndPlayReason);
}
```

### 7.3. Những điều hàm luật bảo đảm trong phạm vi mẫu

`TryRecordPanel` chỉ chấp nhận một Controller đang gắn với PlayerState của World hiện tại; không chọn người bằng tên hiển thị. Quy tắc ID nằm tại GameMode, tập chống trùng thuộc cá nhân và lượt. Sau một lần nhận, số cá nhân được cập nhật rồi tổng chung tăng đúng một.

Trên **đường gọi server đồng bộ của fixture**, không có latent action chen giữa việc kiểm tra và ghi. Delegate thông báo cục bộ có thể gọi người nghe, nên `bApplyingCommand` chặn tái nhập hai lệnh public trong khi đang áp dụng một lệnh; `TGuardValue` trả cờ về giá trị trước đó khi thoát scope bình thường. `FinishRound` là helper private có thể được gọi bên trong lệnh đang áp dụng và cũng giữ guard lúc thông báo. Người nghe vẫn chỉ nên làm mới phần trình bày, không điều phối luật từ callback UI. Đây là guard trên game thread, không phải mutex hay giao dịch nhiều máy.

`BlueprintAuthorityOnly` thể hiện ý định gọi của node Blueprint. Nó không biến một node thành Server RPC và không thay các phép kiểm tra `HasAuthority` trong thân hàm. Client cũng không có instance GameMode để gọi như một đối tượng mạng cục bộ.

`StartNewRound` không tự được gọi ở BeginPlay. Đây là lựa chọn để người học có thể quan sát trạng thái chờ trước khi kích hoạt lượt bằng driver phía server ở mục 10. Không thêm một lệnh khởi tạo lượt từ Widget trên từng máy.

### 7.4. Đồng hồ dùng để quan sát, không tự phong thẩm quyền

GameStateBase có API thời gian server được đồng bộ để client ước tính thời gian của server. [AGameStateBase, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameStateBase?application_version=5.5)

Thay vì giảm một biến replicated mỗi giây, snapshot giữ mốc `DeadlineServerSeconds`. View tính khoảng còn lại từ mốc ấy. Countdown có thể được làm tròn và hiệu chỉnh khi dữ liệu thời gian tới; nó không phải đồng hồ đo có bảo đảm chính xác từng mili giây.

Server vẫn kiểm tra deadline tại lúc xử lý một lần ghi. Nếu timer kết thúc chưa được dispatch đúng tại mốc do nhịp frame, một lời gọi đã quá hạn vẫn bị từ chối. Nếu client tạm hiện 0 giây nhưng pha chưa đổi, giao diện giữ nguyên pha đã nhận; nó không tự ghi Reviewing lên trạng thái gameplay.

## 8. Dựng view chịu được dữ liệu tới muộn

### 8.1. GallerySessionViewLibrary.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "GallerySessionTypes.h"
#include "GallerySessionViewLibrary.generated.h"

class APlayerController;

UCLASS()
class GALLERYSESSION_API UGallerySessionViewLibrary
    : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()

public:
    UFUNCTION(
        BlueprintPure,
        Category = "Gallery",
        meta = (WorldContext = "WorldContextObject"))
    static FGallerySessionView BuildSessionView(
        const UObject* WorldContextObject,
        APlayerController* OwningController);
};
```

### 8.2. GallerySessionViewLibrary.cpp

```cpp
#include "GallerySessionViewLibrary.h"

#include "Engine/Engine.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GallerySessionGameState.h"
#include "GallerySessionPlayerState.h"

namespace GallerySessionPresentation
{
    const TCHAR* PhaseLabel(EGalleryRoundPhase Phase)
    {
        switch (Phase)
        {
        case EGalleryRoundPhase::Inspecting:
            return TEXT("Inspecting");
        case EGalleryRoundPhase::Reviewing:
            return TEXT("Reviewing");
        default:
            return TEXT("Waiting");
        }
    }
}

FGallerySessionView UGallerySessionViewLibrary::BuildSessionView(
    const UObject* WorldContextObject,
    APlayerController* OwningController)
{
    FGallerySessionView View;

    UWorld* World = GEngine
        ? GEngine->GetWorldFromContextObject(
            WorldContextObject,
            EGetWorldErrorMode::ReturnNull)
        : nullptr;

    if (!World)
    {
        return View;
    }

    AGallerySessionGameState* GS =
        World->GetGameState<AGallerySessionGameState>();

    if (!IsValid(GS))
    {
        return View;
    }

    const FGalleryRoundSnapshot Round = GS->GetRoundSnapshot();
    const bool bKnownPhase =
        Round.Phase == EGalleryRoundPhase::Inspecting
        || Round.Phase == EGalleryRoundPhase::Reviewing;

    if (Round.RoundId <= 0
        || !bKnownPhase
        || Round.Target <= 0
        || Round.AcceptedTotal < 0
        || Round.AcceptedTotal > Round.Target)
    {
        View.SharedText = TEXT("Waiting for a valid round");
        return View;
    }

    View.bSharedReady = true;
    View.RoundId = Round.RoundId;
    View.AcceptedTotal = Round.AcceptedTotal;
    View.Target = Round.Target;

    if (Round.Phase == EGalleryRoundPhase::Inspecting)
    {
        const double Remaining = FMath::Clamp(
            Round.DeadlineServerSeconds
                - GS->GetServerWorldTimeSeconds(),
            0.0,
            60.0);

        View.ApproxSecondsRemaining = FMath::CeilToInt32(Remaining);
    }

    View.SharedText = FString::Printf(
        TEXT("Round %d | %s | %d/%d | about %ds"),
        View.RoundId,
        GallerySessionPresentation::PhaseLabel(Round.Phase),
        View.AcceptedTotal,
        View.Target,
        View.ApproxSecondsRemaining);

    if (!IsValid(OwningController)
        || OwningController->GetWorld() != World
        || !OwningController->IsLocalController())
    {
        View.SelfText = TEXT("No local player for this view");
        return View;
    }

    AGallerySessionPlayerState* PS =
        OwningController
            ->GetPlayerState<AGallerySessionPlayerState>();

    if (!IsValid(PS))
    {
        View.SelfText = TEXT("Waiting for your PlayerState");
        return View;
    }

    const FGalleryParticipantSnapshot Self =
        PS->GetParticipantSnapshot();

    if (Self.RoundId != Round.RoundId)
    {
        View.SelfText = TEXT("Waiting for your current round");
        return View;
    }

    if (Self.CreditedPanels < 0 || Self.CreditedPanels > 3)
    {
        View.SelfText = TEXT("Waiting for valid personal data");
        return View;
    }

    View.bSelfReady = true;
    View.PersonalCount = Self.CreditedPanels;
    View.SelfText = FString::Printf(
        TEXT("Your credited panels in round %d: %d"),
        Self.RoundId,
        View.PersonalCount);

    return View;
}
```

### 8.3. Ý nghĩa và giới hạn view

View không gọi GameMode, tăng số, kết thúc lượt hoặc lấy PlayerArray[0] làm “tôi”. `bSelfReady` chỉ xác nhận dữ liệu cá nhân cùng mã lượt, **không** chứng nhận mọi số từ hai Actor thuộc một giao dịch mạng. Không so PersonalCount với tổng trong một frame để kết luận gói tin sai. Cần snapshot giao dịch nhất quán hơn thì phải đổi mô hình, không thêm một cờ UI.

OwningController và WorldContext phải thuộc màn hình hiện hành. Getter template PlayerState có thể null hoặc sai kiểu; nhánh chờ là bình thường. [AController::GetPlayerState, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/GetPlayerState?application_version=5.5) Dedicated server không cần Widget; đọc snapshot server để ghi chứng cứ.

## 9. Nối Blueprint trình bày

### 9.1. Widget cục bộ

Tạo `WBP_GallerySession` có SharedLabel, SelfLabel, biến RefreshTimer và hàm RefreshView:

1. Gọi Build Session View với Get Owning Player.
2. Lưu kết quả vào **một biến local** rồi dùng nó cho cả hai TextBlock; không gọi pure function độc lập cho từng trường và coi là một snapshot.
3. Dùng SharedText/SelfText; spinner dựa vào readiness, không suy từ count0.

Event Construct: clear handle cũ nếu dựng lại, RefreshView ngay, tạo timer lặp **0,2 giây** dẫn tới RefreshView và giữ handle. Event Destruct: clear/invalidate đúng handle. Nhịp 0,2 giây là nhịp UI, không cam kết độ trễ mạng.

### 9.2. Owning player đúng

Tạo `BP_GalleryPlayerController` kế thừa PlayerController:

```text
BeginPlay -> Is Local Controller
 false: kết thúc
 true: Create Widget(WBP_GallerySession, Owning Player=Self)
       -> Add to Viewport
```

Tạo `BP_GallerySessionMode` kế thừa GameMode native của bài, chọn Blueprint Controller này; giữ GameState/PlayerState Class đúng lớp native, chọn mode cho map thử. Không tạo Widget từ GameMode hoặc cho mọi Controller mà server biết. Listen server chỉ có UI cho người cục bộ của nó.

### 9.3. Nếu chuyển sang event-driven

Delegate mẫu chỉ là thông báo local. Vẫn cần đọc ngay, gắn khi GS/PS sẵn có, tháo nguồn cũ khi World/PS thay, callback dựng view từ hai nguồn hiện hành và dọn khi đóng. Countdown cần nhịp trình bày riêng dù state không đổi; không gửi multicast mỗi frame để làm đồng hồ.

## 10. Driver thử nghiệm phía server

### 10.1. Phân biệt driver với cơ chế gameplay

Bộ source phía trên có đầy đủ API luật và trình bày, nhưng không triển khai input người chơi. Để tạo đầu vào có kiểm soát, dùng một Actor Blueprint `BP_GalleryStateDriver` đặt một lần trong level thử. Đây là **driver học tập**, không phải hệ thống tương tác gửi yêu cầu qua mạng.

Actor này không cần replicate. Vì Actor đặt trong level có thể hiện diện ở nhiều World của phiên thử, graph phải chặn mọi đường chạy luật bằng `Switch Has Authority`. Chỉ nhánh Authority khởi động timer driver; Remote kết thúc.

Tạo các biến:

| Biến | Kiểu | Giá trị đầu |
| --- | --- | --- |
| DriverTimer | TimerHandle | chưa có |
| Stage | Integer | 0 |
| A | PlayerController reference | rỗng |
| B | PlayerController reference | rỗng |
| Mode | GallerySessionGameMode reference | rỗng |
| CompleteWithB | Boolean, Instance Editable | true |

Không gắn A/B với giả định “array index 0 luôn là host”. Driver chỉ chọn **hai Controller khác nhau ở server**, ghi lại nhãn A/B cho đúng lần thử và giữ các tham chiếu ấy suốt kịch bản.

### 10.2. Graph PollDriver

Event BeginPlay → Switch Has Authority → nhánh Authority tạo timer lặp **2 giây** gọi `PollDriver`. Event EndPlay dọn DriverTimer.

`PollDriver` chạy theo Stage:

**Stage 0 — chờ fixture đủ điều kiện**

1. Get Game Mode → cast `GallerySessionGameMode`, nếu chưa có thì ghi tình trạng chờ, không tăng Stage.
2. Get All Actors of Class `PlayerController` trên **World server này**.
3. Chọn hai Controller hợp lệ khác nhau có PlayerState cast được về `GallerySessionPlayerState`.
4. Kiểm tra PlayerState của chúng có trong PlayerArray của GameState hiện hành. Chưa đủ hai người thì tiếp tục chờ, không mở lượt chỉ để khớp thời gian timer.
5. Gán hai Controller được chọn vào A/B, log PlayerId hiện hành kèm nhãn. Thứ tự mảng chỉ giúp chọn hai ứng viên của fixture, không là khóa nghiệp vụ.
6. Gọi `Mode.StartNewRound`. Chỉ khi trả true mới đặt Stage=1; false thì lưu lỗi và dừng driver để điều tra, không gọi lặp StartNewRound vô hạn.

**Các Stage còn lại**

| Stage trước gọi | Lời gọi từ driver server | Giá trị trả về kỳ vọng | Stage sau |
| --- | --- | --- | --- |
| 1 | TryRecordPanel(A, PANEL_A) | true | 2 |
| 2 | TryRecordPanel(A, PANEL_A) | false, trùng | 3 |
| 3 | TryRecordPanel(A, PANEL_B) | true | 4 |
| 4, CompleteWithB=true | TryRecordPanel(B, PANEL_C) | true | dừng timer |
| 4, CompleteWithB=false | Không gửi đóng góp cuối | không có | dừng timer |

Sau mỗi lời gọi, log giá trị trả về cùng snapshot server của GameState và hai PlayerState. Nếu A/B mất hiệu lực hoặc kết quả khác oracle, dừng driver và ghi Stage đầu tiên lệch; không chọn người thay thế giữa lượt rồi tiếp tục coi là cùng ca.

**Quan trọng:** Tăng Stage sau lời gọi trùng ở Stage 2 dù false là kết quả đúng của ca. Phân biệt “false được dự đoán” với “false bất ngờ”. Không lấy một nhánh Branch chung “false thì retry” cho mọi lời gọi.

Hai giây giữa Stage giúp quan sát thủ công; không phải timeout chứng minh client đã nhận. Không cần client nhận đủ mọi Stage để bảng trạng thái cuối hội tụ đúng.

### 10.3. Oracle trên server

Bảng sau giả định hai người đã có PlayerState, gọi đầy đủ và chưa hết 60 giây:

| Mốc | Pha | Tổng | A | B |
| --- | --- | ---: | ---: | ---: |
| Trước StartNewRound | Waiting, RoundId=0 | 0 | chưa khởi tạo lượt | chưa khởi tạo lượt |
| StartNewRound thành công | Inspecting, RoundId=1 | 0 | 0 | 0 |
| A/PANEL_A | Inspecting | 1 | 1 | 0 |
| A/PANEL_A lần nữa | Inspecting | 1 | 1 | 0 |
| A/PANEL_B | Inspecting | 2 | 2 | 0 |
| B/PANEL_C | Reviewing | 3 | 2 | 1 |
| Gọi thêm sau Reviewing | Reviewing | 3 | 2 | 1 |

Không cộng tổng theo số node đã gọi: lời gọi trùng và lời gọi sau kết thúc không tạo đóng góp.

### 10.4. Luồng trạng thái và quan sát

```mermaid
flowchart TD
    A["Driver server chờ hai người"] --> B["GameMode kiểm tra bắt đầu lượt"]
    B --> C["Reset PlayerState theo RoundId mới"]
    C --> D["Công bố GameState Inspecting"]
    D --> E["Server nhận một ID bảng"]
    E --> F{"Đúng lượt và chưa hết hạn"}
    F -->|Không| G["Từ chối không tăng số"]
    F -->|Có| H{"ID hợp lệ và chưa nhận của người này"}
    H -->|Không| G
    H -->|Có| I["Tăng số PlayerState và tổng GameState"]
    I --> J{"Đủ mục tiêu hoặc tới hạn"}
    J -->|Có| K["GameState Reviewing"]
    J -->|Chưa| E
    D --> L["Client đọc phần chung đã nhận"]
    I --> L
    K --> L
    L --> M{"Có PlayerState cùng RoundId"}
    M -->|Không| N["Hiện chung và chờ cá nhân"]
    M -->|Có| O["Hiện cả chung và cá nhân"]
    N --> L
```

Các đường sang client biểu diễn việc quan sát dữ liệu **sau khi nhận**, không cam kết mọi nhánh server đều phát sinh một frame UI tương ứng. Chu trình chờ là đọc lại có điều kiện, không là vòng while chiếm game thread.

## 11. Kiểm tra và bằng chứng

Chọn `BP_GallerySessionMode` cho `L_GalleryStateLab`, đặt một driver, compile source/Blueprint trước khi chạy. Nếu lỗi, dừng ở lỗi đầu tiên. Thử hai người bằng cửa sổ riêng, ghi rõ listen/dedicated và số process; đối chiếu A/B với nhãn driver, không mặc định A là host.

Epic hướng dẫn cấu hình multiplayer Editor và phân biệt dedicated không có người cục bộ. Tên tùy chọn có thể khác theo bản cài đặt. [Testing Multiplayer, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/testing-multiplayer-in-unreal-engine?application_version=5.6)

| Ca độc lập | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| C01 | Phiên mới, CompleteWithB=true | 3/3, A=2, B=1, Reviewing |
| C02 | Phiên mới, CompleteWithB=false | Tổng 2 tới deadline, sau đó Reviewing |
| C03 | PANEL_UNKNOWN trong lượt mới | false, không đổi số |
| C04 | A/PANEL_A hai lần | Chỉ lần đầu tăng |
| C05 | StartNewRound khi Inspecting | false, không reset deadline/số |
| C06 | StartNewRound sau Reviewing | Mã tăng, tổng/cá nhân hiện có về 0 |
| C07 | Nối C sau khi tổng đã là 2 | C đọc phần chung hiện hành, cá nhân 0 cùng lượt |
| C08 | View có GS nhưng thiếu PS hoặc khác mã | Chung hiện được, cá nhân chờ |
| C09 | A có 2 rồi rời | Tổng đã nhận không tính lại theo roster |
| C10 | Dedicated thực sự | Không Widget server, client đọc state |

C07 phải là nối **sau** tiến triển, không phải ba cửa sổ khởi tạo đồng thời. Dùng harness kết nối local đã chuẩn bị; bài không triển khai session discovery. Chưa có harness thì ghi chưa thử. C08 có thể kiểm tra qua harness view; ghi rõ mức bằng chứng, không nhận là đã tái hiện một thứ tự nhận mạng cụ thể.

Phiếu sau là mẫu **chưa chạy**:

```json
{
  "caseId": "C01",
  "enginePatchBuild": null,
  "netMode": null,
  "processCount": null,
  "serverSnapshot": null,
  "clientASnapshot": null,
  "clientBSnapshot": null,
  "evidenceStatus": "NOT RUN"
}
```

`null` là chưa quan sát, không phải số 0. Khi chạy, lưu round/phase/count/readiness, log từng máy, thời điểm và cách gắn A/B. Không chép oracle vào observed. Review code không là replication pass; listen không chứng minh dedicated, hai cửa sổ một process không thay packaged/thiết bị đích.

### 11.1. Cổng nghiệm thu không thay bằng số cửa sổ đã mở

Hồ sơ cần gắn với đúng chín tệp native, dependency của module, Blueprint mode/controller/widget, map và graph driver của ca. Ghi engine patch/build đầy đủ, NetMode của từng máy, số process, nhãn A/B và Stage đầu tiên lệch. Các cổng dưới đây đều **NOT RUN** tại thời điểm biên soạn; mã có guard hoặc bảng có expected không phải bằng chứng đã đi qua nhánh ấy.

| Cổng | Bằng chứng cần giữ trong lượt thực hành | Trạng thái hiện có |
| --- | --- | --- |
| Tích hợp | UHT/compiler chấp nhận đủ tệp; mode, state classes và module macro thực tế khớp | NOT RUN |
| Luật server | C01 có bool từng Stage, lần trùng bị từ chối, cuối Reviewing với tổng 3, A=2, B=1 | NOT RUN |
| View chờ và số 0 | Ba fixture view của bài 5 phân biệt thiếu phiên, thiếu cá nhân và cá nhân 0 hợp lệ; ghi đúng mức harness | NOT RUN |
| Hội tụ client | Đọc RoundId/pha/tổng cuối ở từng client; không đòi mọi số trung gian xuất hiện | NOT RUN |
| Hạn và mở lượt mới | C02/C05/C06 chạy độc lập; giữ snapshot trước/sau, deadline và bool trả về | NOT RUN |
| Vào muộn và rời | C07/C09 có thao tác kết nối/rời sau tiến triển thực, không thay bằng các cửa sổ khởi tạo cùng lúc | NOT RUN |
| Kết thúc và môi trường mạng | Timer driver/widget được dọn; dedicated được ghi là một cấu hình riêng, không suy từ host có UI | NOT RUN |

Nếu build chưa đạt, giữ các cổng runtime ở NOT RUN và dừng tại lỗi tích hợp đầu tiên. Nếu Stage 0 chưa tìm đủ hai Controller/PlayerState đúng World, ghi đang chờ setup, không báo luật FAIL và cũng không nhận C01 PASS. Driver chưa có một ngân sách chờ tổng thể; người thực hành phải chủ động dừng ca không đủ điều kiện, không biến chờ vô hạn thành kết luận dữ liệu mạng đã mất. Kết quả của harness view chỉ chứng minh nhánh presentation với đầu vào đó, không chứng minh một thứ tự truyền mạng đã được tái hiện.

## 12. Lý do thiết kế và nhánh ngoại lệ

| Quyết định | Lý do và đánh đổi |
| --- | --- |
| Tổng được luật server tích lũy | Không tụt khi người rời; roster không là lịch sử đầy đủ |
| Chống trùng cá nhân theo lượt | A/B có thể cùng một ID; reconnect mới chưa khôi phục tập cũ |
| Snapshot gọn theo chủ thể | Invariant rõ; không nhét Widget, lịch sử hay bí mật vào đó |
| Getter giá trị, view chỉ đọc | UI có thể nói “đang chờ”; không nắm quyền ghi luật |
| Deadline chung, countdown local | Ít cập nhật số đếm; server vẫn quyết định hết hạn |

Thiếu GS đúng lớp hoặc PlayerArray có sai lớp: server từ chối trước khi reset, driver dừng lưu cấu hình lỗi. Sai/trùng ID: từ chối không tăng. Quá hạn: chuyển Reviewing và từ chối. Thiếu PS hoặc khác mã lượt trên client: chờ, không sửa state remote.

Muốn lưu đóng góp của người đã rời cần record lượt và khóa người tham gia thích hợp; tên hiển thị/index không giải quyết identity. Một nhánh có code chưa chứng minh đã được thực thi.

### 12.1. Bàn giao ca đầu-cuối và giới hạn của nhánh từ chối

Đầu vào baseline gồm hai người A/B đã được driver gắn nhãn, danh sách ba ID cố định và deadline 60 giây World server; bộ đầu ra là source, cấu hình asset, graph điều khiển cùng hồ sơ C01. Lần gọi trùng ở Stage 2 phải trả false nhưng vẫn chuyển Stage vì đó là oracle của ca; một false do A mất PlayerState lại làm dừng ca. Không dùng chung một nhánh retry cho hai tình huống khác ý nghĩa.

Năm quyết định trên bổ sung cho nhau: aggregate bảo toàn phần đã nhận khi roster đổi; tập ID cá nhân xác định đúng phạm vi chống trùng; snapshot theo chủ thể giữ dữ liệu gọn; view chỉ đọc không giành quyền ghi; deadline dùng chung tránh gửi một số đếm mỗi frame. Đổi một hợp đồng phải đổi cả oracle liên quan. Chẳng hạn chuyển sang chống trùng toàn nhóm cần tập ID chung và ca A/B cùng PANEL_A mới, không chỉ đổi chuỗi UI.

**Ngoại lệ trước commit:** StartNewRound kiểm tra World, GameState, pha và kiểu các hàng PlayerArray trước khi reset. Nó không tự đòi đúng hai người; điều kiện hai người của baseline thuộc driver. Có sai kiểu thì dừng kiểm tra cấu hình, không xóa hàng khỏi roster chỉ để hàm qua. Trong TryRecordPanel, ID sai/trùng và Controller không thuộc World hiện hành không tạo đóng góp; lệnh đã quá hạn có thể làm pha chuyển Reviewing rồi trả false, nên false không luôn có nghĩa mọi trường đều giữ nguyên.

**Ngoại lệ khi đọc:** SharedReady cần snapshot lượt hợp lệ, không chỉ con trỏ GS khác null. SelfReady còn cần owning Controller local đúng World, PS đúng kiểu, cùng RoundId và count trong miền. Thiếu điều kiện thì giữ placeholder của đúng phần; không tạo PlayerState thủ công trên client, không ghi 0 vào snapshot remote để làm spinner biến mất. Các guard này không sửa được một cấu hình mode sai; chúng chỉ không công bố dữ liệu chưa đạt hợp đồng.

## 13. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân/hệ quả | Cách sửa |
| --- | --- | --- |
| Host đúng, remote thiếu | UI đọc GameMode chỉ tồn tại tại server; remote không có nguồn trình bày | Dùng BuildSessionView từ GS/PS đúng World và giữ ca remote riêng, không lấy host PASS thay cho client |
| Mọi người cùng số cá nhân | Lấy hàng đầu roster thay quan hệ sở hữu, nên nhiều màn hình chọn cùng người | Truyền Get Owning Player của chính Widget; ghi nhãn Controller/PlayerState của lượt thử |
| Vào muộn cứ 0 | Chỉ chờ event đã xảy ra trước lúc mở UI; dữ liệu hiện có bị bỏ qua | RefreshView ngay ở Construct rồi tiếp tục làm mới; không phát lại đóng góp để kích event |
| Tổng tăng theo OnRep | Callback bị dùng như event log nên số phụ thuộc số lần nhận/cách gộp thay đổi | Chỉ luật server tăng AcceptedTotal; callback client dựng lại view từ snapshot hiện hành |
| Lượt mới còn số cũ | Hai Actor đang mang mã lượt khác nhau, ghép thành dữ liệu chưa có nghĩa | Hiện shared của lượt mới và chờ self cùng RoundId, không chép count lượt cũ sang |
| Thiếu PS mà UI ghi 0 | Không tách readiness khỏi giá trị mặc định; thiếu dữ liệu bị báo là đã xác nhận | Giữ SelfReady=false và placeholder; chỉ hiện 0 khi PS đúng kiểu/cùng lượt đã qua kiểm tra |
| Tổng tụt khi người rời | Tính lại từ roster trái hợp đồng tổng tích lũy; mất phần đã nhận của người rời | Giữ aggregate do server cập nhật, muốn lịch sử phải thiết kế record riêng |
| Client tự kết thúc | Dùng countdown local làm luật; ước tính thời gian bị hiểu thành quyết định | Cho countdown về 0 nhưng tiếp tục hiển thị pha authoritative; server xét deadline |
| AuthorityOnly bị coi là RPC | Nhầm metadata với giao tiếp, nên graph remote tưởng đã gửi lệnh | Giữ HasAuthority và driver server-local; request gameplay thật cần hợp đồng riêng ngoài ca |
| PS làm lộ bí mật | Dữ liệu gửi rộng dù UI không hiển thị; ẩn chữ không thay phạm vi phân phối | Loại bí mật khỏi snapshot công khai, thiết kế nơi chứa/phân phối đúng nhu cầu trước khi thêm trường |
| Timer gọi Widget đã đóng | Không dọn handle theo vòng đời; callback tiếp tục dùng trình bày cũ | Lưu RefreshTimer, clear/invalidate khi Destruct và dọn lịch cũ trước khi Construct tạo lại |
| Không thấy 1/2 nên tăng bù | Nhầm state với lịch sử; tự cộng client gây lệch tổng đã xác nhận | Đối chiếu lượt/pha/state cuối, không tăng bù; nhu cầu mỗi sự kiện cần một contract lịch sử khác |

State của World không là lưu bền qua map. Đọc đúng lớp nhưng từ World khác vẫn sai; giữ WorldContext hiện hành. Guard tái nhập không là khóa đa luồng.

## 14. Bài thực hành độc lập

### Bài 1. Chọn đúng nơi biểu diễn

Một trò chơi tham quan thư viện có bốn dữ kiện:

1. Lượt đang ở pha Thảo luận.
2. Minh đã nộp 2 câu trả lời.
3. Widget của Lan đang mở tab Lịch sử.
4. Luật không chấp nhận câu trả lời sau hạn.

Đặt từng dữ kiện vào GameState, PlayerState, presentation hoặc logic luật. Giải thích vì sao số của Minh không nên nằm trên Pawn nếu muốn nó còn qua thay Pawn trong cùng lượt.

### Bài 2. Hai phần dữ liệu chưa cùng lượt

Client đang có:

```text
GameState: RoundId=8, AcceptedTotal=1, Target=3, Inspecting
MyPlayerState: RoundId=7, CreditedPanels=2
```

View nên hiện phần nào? Có được ghi “bạn đã đóng góp 2 trong lượt 8” không? Đề xuất cờ readiness và chuỗi chờ, không sửa dữ liệu remote.

### Bài 3. Phân biệt tổng với roster

Trong một lượt, A được nhận 2 và B được nhận 1; sau đó A rời. Theo hợp đồng của ca này:

- AcceptedTotal là bao nhiêu?
- Cộng những hàng còn trong roster có nhất thiết cho cùng số không?
- Nếu muốn hiện đóng góp lịch sử của A, thông tin nào đang thiếu trong thiết kế?

### Bài 4. Suy luận từ quan sát client

Server ghi 0→1→2→3. Client chỉ thấy 0→3 và cuối cùng Reviewing. Một bạn kết luận “hai lần chấp nhận đã bị mất, phải tăng thêm 2 ở client”.

Phản biện kết luận. Nêu phép đối chiếu phù hợp với UI trạng thái và một nhu cầu thật sự đòi hỏi thiết kế event/history riêng.

### Bài 5. Giá trị 0 và dữ liệu chưa có

Thiết kế ba test view:

- Không có GameState.
- Có snapshot chung hợp lệ RoundId=5, Target=3, Inspecting trên GameState nhưng chưa có PlayerState của owning player.
- Có snapshot chung hợp lệ như trên, có cả hai cùng RoundId=5 và CreditedPanels=0.

Nêu expected readiness và cách hiển thị số cho từng test. Không lấy timeout cố định để thay các điều kiện dữ liệu.

### Bài 6. Đổi luật chống trùng

Sản phẩm đổi thành “mỗi ID bảng chỉ được cả nhóm ghi nhận một lần trong lượt”. Với hai người A/B đều nộp PANEL_A, hiện thực hiện tại có đáp ứng không? Nơi kiểm tra và tập chống trùng mới nên thuộc phía nào? Không triển khai một đường client tự cộng điểm.

## 15. Câu hỏi tự kiểm tra

1. “PlayerState của tôi” có đồng nghĩa với “chỉ máy tôi biết dữ liệu đó” không?
2. Client không lấy được instance GameMode có cản việc hiển thị tiến độ chung không?
3. Vì sao mã lượt phải nằm trong cả snapshot cá nhân?
4. Khi SelfReady=true, có được khẳng định tổng và số cá nhân được nhận cùng một giao dịch mạng không?
5. RepNotify nên tăng đóng góp hay chỉ làm mới view trong ca này?
6. Một người vào muộn có cần nhận lại mọi lần gọi đã làm tổng từ 0 lên 2 không?
7. Vì sao không lấy PlayerArray[0] làm owning player?
8. Vì sao sau hạn server vẫn kiểm tra deadline trong TryRecordPanel dù đã có timer?
9. Chạy được trên listen server có chứng minh dedicated UI đúng không?
10. Hai delegate local của ví dụ có tự gửi thông điệp qua mạng không?

## 16. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Pha chung nằm trong GameState; số nộp của Minh thuộc PlayerState của Minh; tab của Lan thuộc UI cục bộ; điều kiện chấp nhận sau hạn thuộc logic luật phía server. Pawn là thực thể điều khiển có thể đổi, không phải chủ thể của dữ kiện người tham gia trong lượt theo hợp đồng này.

**Bài 2.** Phần chung có thể hiển thị lượt 8 và tổng 1/3. Phần cá nhân phải chờ vì mã 7 khác 8; đặt SharedReady=true, SelfReady=false và thông báo đang chờ dữ liệu cá nhân của lượt hiện hành. Không chuyển số 2 từ lượt trước sang và cũng không gán số 0 như thể đã nhận dữ liệu.

**Bài 3.** Tổng vẫn là 3 vì định nghĩa tích lũy của lượt bao gồm đóng góp đã nhận của người rời. Roster hiện hành không nhất thiết còn A nên tổng hàng có thể khác. Muốn giữ lịch sử A cần record đóng góp của lượt, khóa người tham gia đúng phạm vi và chính sách tồn tại/hiển thị; giữ Controller cũ hoặc một index không giải quyết identity.

**Bài 4.** Bản sao property phục vụ trạng thái hiện tại; không nhận mọi số trung gian không chứng minh server bỏ mất hai đóng góp. So state cuối, mã lượt và oracle server. Không tăng bù ở client vì tạo sai lệch. Một nhật ký kiểm toán hoặc hiệu ứng phải phát đúng mỗi sự kiện cần record/event contract riêng thay vì suy số lần từ callback property.

**Bài 5.** Không có GS: cả hai cờ false, chờ phiên. Có GS hợp lệ nhưng chưa PS: shared true, self false, hiện phần chung và placeholder cá nhân. Cả hai mã 5, count0: cả hai true và hiện số cá nhân 0. Boolean readiness phân biệt thiếu với giá trị rỗng hợp lệ.

**Bài 6.** Hiện thực đang chống trùng theo từng PS nên A/PANEL_A và B/PANEL_A đều có thể được nhận nếu lượt còn mở; chưa đáp ứng luật mới. Server cần một tập ID dùng chung theo lượt do logic luật quản lý, kiểm tra trước khi ghi cá nhân/tổng và reset đúng lúc bắt đầu. Phải cập nhật oracle và cách xử lý nhánh từ chối; UI chỉ phản ánh kết quả.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Không. Cá nhân là phạm vi ý nghĩa; PlayerState thường replicate cho nhiều người. Bí mật cần chính sách phân phối riêng.
2. Không. UI dùng GameState và PlayerState đúng World, không cần instance luật server.
3. Để biết số cá nhân thuộc lượt nào, tránh ghép dữ liệu cũ vào phần chung của lượt mới.
4. Không. Cờ chỉ xác nhận dữ liệu cá nhân đang đọc hợp lệ và cùng mã lượt; không làm hai Actor cập nhật nguyên tử.
5. Chỉ làm mới view. Quyết định và tăng số nằm ở server.
6. Không. Snapshot hiện hành cho biết tổng 2 và ngữ cảnh; lịch sử chỉ cần khi sản phẩm yêu cầu.
7. Thứ tự roster không phải quan hệ sở hữu màn hình. Owning Controller xác định người cục bộ của Widget.
8. Timer phụ thuộc nhịp dispatch; lệnh quá hạn vẫn phải bị chặn theo thời gian server hiện tại.
9. Không. Host vừa có authority vừa có local UI nên có thể che sai đường dữ liệu. Cần thử dedicated thực sự và ghi bằng chứng riêng.
10. Không. Chúng chỉ broadcast trên instance tại máy đó; replication property mới mang trạng thái giữa các máy trong ví dụ.

</details>

## 17. Checklist nghiệm thu trạng thái và trình bày

- [ ] Mỗi trường đã được phân loại theo phiên, cá nhân hay trình bày.
- [ ] GameState và PlayerState Class của GameMode đúng lớp native.
- [ ] Property replicated có đăng ký lifetime và Super được gọi.
- [ ] Mọi đường ghi mẫu chỉ chạy tại authority.
- [ ] Snapshot cá nhân mang mã lượt, không chỉ một số đếm.
- [ ] Widget dùng đúng owning player và WorldContext.
- [ ] Đọc ban đầu không phụ thuộc một callback tương lai.
- [ ] Chưa có dữ liệu được biểu diễn riêng với count0 hợp lệ.
- [ ] UI không quyết định kết thúc lượt bằng countdown của client.
- [ ] Driver server ghi Stage cùng giá trị trả về, phân biệt từ chối dự kiến.
- [ ] Tổng được hiểu theo hợp đồng tích lũy, không tự tính lại từ roster.
- [ ] Timer driver và timer Widget được dọn khi kết thúc.
- [ ] Late join, nhiều process và dedicated chỉ được đánh đạt khi đã thử thật.
- [ ] Không có bí mật trong các property công khai của PlayerState.
- [ ] Bằng chứng observed được tách khỏi oracle và giữ NOT RUN nếu chưa chạy.

## 18. Tài liệu tham khảo chính thức

- [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): trách nhiệm các lớp.
- [Replicate Actor Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6): lifetime, RepNotify.
- [Property Replication, UE 5.2](https://dev.epicgames.com/documentation/en-us/unreal-engine/property-replication-in-unreal-engine?application_version=5.2): trạng thái so với thay đổi trung gian.
- [Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine): giới hạn thứ tự nhận; trang không ghim phiên bản hiện hiển thị UE 5.9, không phải bằng chứng fixture đã build trên nhánh đó.
- [APlayerState, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerState?application_version=5.5): dữ liệu người chơi.
- [AGameStateBase, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameStateBase?application_version=5.5): PlayerArray/thời gian server.
- [AController::GetPlayerState, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AController/GetPlayerState?application_version=5.5): getter và null.
- [Testing Multiplayer, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/testing-multiplayer-in-unreal-engine?application_version=5.6): các môi trường thử.
- [TGuardValue, Core API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/Templates/TGuardValue?application_version=5.5): guard cờ, include Templates/UnrealTemplate.h.

Không coi trang API nhánh khác hoặc oracle của bài là bằng chứng mã đã build trên 5.6.

