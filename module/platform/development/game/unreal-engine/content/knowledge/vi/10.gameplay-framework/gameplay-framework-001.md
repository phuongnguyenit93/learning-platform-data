# Phân chia luật chơi, trạng thái chung và trạng thái người chơi

> **Trọng tâm bài học:** Trong một lượt tham quan triển lãm ảo nhiều người, người ra quyết định không đồng nhất với nơi công bố quyết định. **Nguyên tắc cốt lõi:** Hãy để GameMode xét luật trên máy chủ, GameState trình bày tiến độ chung và PlayerState giữ phần tiến độ gắn với từng người; “gắn với từng người” không có nghĩa dữ liệu đó bí mật với những người khác.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại một yêu cầu thành luật quyết định, trạng thái chung, trạng thái người chơi hoặc thông tin trình bày cục bộ.
2. Giải thích vì sao client không nên lấy instance GameMode để đọc tiến độ của lượt đang chạy.
3. Tổ chức ba lớp C++ với đường ghi có chủ đích, thay vì cho mọi Blueprint tự sửa các biến của trận.
4. Thiết kế lượt có người vào muộn, người rời đi, yêu cầu lặp và yêu cầu thuộc lượt cũ.
5. Lập bảng kỳ vọng trên server rồi thu bằng chứng riêng trên client, không suy ra việc đồng bộ tức thời từ thứ tự câu lệnh C++.
6. Nhận biết phần nào của ví dụ chưa phải một hệ thống tương tác mạng hoặc lưu tiến độ hoàn chỉnh.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Gameplay Framework** trong module Unreal Engine với Blueprint và C++. Mẫu là một phòng triển lãm hợp tác, không có cơ chế chiến đấu. Người tham quan xác nhận ba trạm học tập; nhóm hoàn tất lượt sau bốn xác nhận hợp lệ.

**Mức xác minh của bài:** Mã, cấu hình và bảng kiểm bên dưới là tài liệu thực hành được thiết kế để người học tích hợp. Chưa có lần build, Unreal Header Tool, PIE, dedicated server hoặc bản đóng gói nào được thực hiện cho bài này. Mọi kết quả mang nhãn “kỳ vọng” phải được đối chiếu với môi trường thực trước khi gọi là đạt.

Ta dùng cặp `AGameModeBase`–`AGameStateBase` và trạng thái lượt tự định nghĩa. Không dùng state machine của `AGameMode`, không triển khai seamless travel, tài khoản, backend, lưu file, RPC tương tác hoặc phát hiện vị trí người chơi. Đó là giới hạn chủ động, không phải các tính năng engine không hỗ trợ.

## 2. Ba vai trò, không phải ba chỗ để đặt biến tùy ý

### 2.1. GameMode: nơi áp dụng luật

GameMode mô tả cách phiên chơi vận hành. Instance của nó chỉ có trên server trong trò chơi mạng; client từ xa không có một bản GameMode sống để đọc dữ liệu thay đổi. Thông tin mà client cần xem phải được công bố qua một chủ thể phù hợp. [Game Mode and Game State, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6)

Trong thiết kế của bài, những việc sau là **quyết định**:

- Đã có ít nhất hai người sẵn sàng để mở lượt chưa?
- Mã trạm có thuộc danh sách được cho phép không?
- Người này có thuộc tập người tham gia được chốt ở đầu lượt không?
- Trạm này đã được người đó xác nhận trong chính lượt này chưa?
- Xác nhận mới có làm nhóm chạm mục tiêu và đóng lượt không?

GameMode không cần biến mọi hàm thành RPC. Một hàm C++ bình thường gọi trên server vẫn là hàm server-local. Việc hàm nằm trong GameMode không tự cung cấp đường truyền lệnh từ client tới server.

### 2.2. GameState: bản công bố của lượt

GameState tồn tại ở phía server và có các bản sao phục vụ client. Nó phù hợp với thông tin trận/phiên mà nhiều người cần xem. [AGameStateBase API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AGameStateBase?application_version=5.5)

Trong ca triển lãm, bảng ở cửa phòng cần:

- Mã lượt `RoundId`.
- Giai đoạn `Waiting`, `Active` hoặc `Finished`.
- Tổng số xác nhận đã được chấp nhận.
- Mục tiêu chung của lượt.

Bảng không cần tự chạy lại luật để quyết định “đã xong”. Nó đọc giai đoạn do server công bố. Trạng thái hiển thị có thể chậm hơn trạng thái server trong khoảng đồng bộ; một khung hình UI chưa đổi không phải bằng chứng server đã từ chối thao tác.

### 2.3. PlayerState: dữ liệu về một người, không phải kho bí mật

PlayerState mô tả người tham gia, ví dụ tên hiển thị hoặc kết quả trong phiên. Trong mô hình thông thường, PlayerState được replicate tới các client, khác với việc chỉ có PlayerController cục bộ của mỗi người. [Gameplay Framework Quick Reference](https://dev.epicgames.com/documentation/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?lang=en-US), [APlayerState API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerState?application_version=5.5)

Trong bài, PlayerState giữ mã lượt mà người đó được nhận vào và bitmask ba trạm đã xác nhận. Đây là dữ liệu có thể đưa lên bảng công khai. Không đặt mật khẩu, token đăng nhập, đáp án chưa công bố hoặc thông tin cá nhân nhạy cảm vào đó rồi cho rằng “mỗi người có một object” đồng nghĩa “chỉ người ấy đọc được”.

### 2.4. Kiểm tra ranh giới ngoài ba lớp

Camera và dòng chữ được bôi sáng là trình bày cục bộ, không đưa vào GameState chỉ để “mọi biến ở một chỗ”. Lưu tiến độ sau khi tắt ứng dụng cần thiết kế lưu bền riêng. Luồng gửi yêu cầu từ UI cần gắn với connection thật, không được suy ra từ ba getter.

Khi review, hỏi: bỏ UI thì luật còn hoạt động không; đổi Pawn thì dữ liệu người ở đâu; remote đọc trạng thái chung mà không cần GameMode được không?

## 3. Tách quyền quyết định, phạm vi đọc và vòng đời

Ba trục này dễ bị nhập làm một.

### 3.1. Đúng nơi lưu không tự tạo đúng đường ghi

Đưa `AcceptedTotal` sang GameState chưa đủ nếu mười Blueprint vẫn có quyền cộng trực tiếp. Trong mẫu, biến công bố được giữ private; GameMode là lớp bạn được phép cập nhật qua các phương thức nội bộ. Getter trả bản sao struct để người đọc không nhận một tham chiếu mutable tới dữ liệu sống.

Cách dùng `friend` ở đây chỉ tạo ranh giới API trong C++; nó không phải cơ chế bảo mật mạng hoặc sự thay thế cho kiểm tra quyền trên server. Nó giúp đọc code: chỉ ba điểm ghi được dự kiến là mở lượt, nhận xác nhận và đóng lượt.

### 3.2. Đúng phạm vi đọc không có nghĩa là nhất quán tức thời

Một client có thể nhận GameState của lượt 2 trong khi PlayerState của một người vẫn đang thể hiện lượt 1. Vì thế cả hai cấu trúc đều có `RoundId`. Người đọc phải so mã trước khi kết hợp chúng.

Ví dụ:

```text
GameState:  RoundId=2, Phase=Active, AcceptedTotal=0
Player A:   RoundId=1, StationMask=3

Không hiển thị "A đã có 2 trạm của lượt 2".
Hiển thị "đang đồng bộ tiến độ lượt" hoặc chờ dữ liệu khớp.
```

Đây là quy tắc trình bày do bài đề xuất. Nó không làm nhiều Actor trở thành một transaction mạng. Tài liệu Epic lưu ý thứ tự callback replicate giữa các biến không nên được giả định; ghép dữ liệu liên quan trong struct có thể giúp tổ chức việc nhận, nhưng vẫn phải xử lý quan hệ giữa các object. [Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine)

### 3.3. Gắn với người không có nghĩa là sống mãi

PlayerState không thay thế lưu bền. Mẫu chỉ reset khi mở lượt mới trong cùng World, không triển khai copy/reinitialize của travel hoặc nhận diện tài khoản kết nối lại. Muốn tiếp tục tiến độ sau đăng xuất phải có khóa nhận diện, chính sách khôi phục và nơi lưu phù hợp; không dùng raw pointer hoặc chỉ số PlayerArray làm danh tính.

## 4. Hợp đồng ca mẫu: lượt xác nhận của phòng triển lãm

### 4.1. Dữ kiện cố định

- Có ba mã trạm: `GLASS`, `TEXTILE` và `CERAMIC`.
- Mỗi người tham gia được đóng góp tối đa một xác nhận ở từng trạm trong một lượt.
- Cần ít nhất hai controller hợp lệ đã đăng ký để mở lượt.
- Mục tiêu chung là bốn xác nhận; hoàn tất ngay ở xác nhận thứ tư.
- Một lượt mới tăng `RoundId` và xóa tiến độ của tập người đang kết nối được nhận vào lượt.
- Tập người tham gia được chốt khi mở lượt. Người vào muộn có thể đọc bảng chung, nhưng đợi lượt kế tiếp mới đóng góp.
- Người rời đi không làm trừ những đóng góp đã được chấp nhận trước đó.
- Mẫu không tự hủy lượt khi số người còn lại giảm dưới hai. Bốn xác nhận có thể trở nên không đạt được; điều phối viên có thể đóng lượt bằng API dừng thủ công.

Quy tắc cuối cố ý làm rõ một lựa chọn sản phẩm. Không được suy luận rằng “hai người để mở” đồng nghĩa “luôn tự động hủy khi còn một người”. Muốn hành vi khác phải sửa hợp đồng và ca kiểm tra.

### 4.2. Các bất biến

Trong một lượt Active:

1. `0 <= AcceptedTotal <= TargetTotal`.
2. Một bit đã bật của người tham gia không bị bật thêm lần nữa để cộng điểm.
3. Dữ liệu người tham gia hợp lệ có `RoundId` bằng mã lượt chung.
4. Phần đóng góp của người rời đi vẫn nằm trong tổng đã nhận.
5. Không nhận thêm xác nhận sau khi `Phase=Finished`.
6. Yêu cầu chứa mã lượt cũ không sửa tổng hoặc dữ liệu người.
7. Chỉ đường điều phối server-local của mẫu được phép gọi API thay đổi luật.

Không có bất biến “tổng bằng tổng mask của các PlayerState đang hiện có”. Sau khi một người rời đi, object của họ có thể không còn trong danh sách mà client đang xem, trong khi đóng góp của họ vẫn được giữ trong tổng. Cần một sổ đóng góp lịch sử nếu sản phẩm muốn dựng lại tổng từ từng hàng đã rời phòng.

### 4.3. Kết quả từ chối

API trả `bool` và một mã lỗi chuỗi, để người chạy biết cổng nào không đạt:

| Mã | Ý nghĩa trong mẫu |
|---|---|
| `NOT_AUTHORITY` | Không ở đường server hợp lệ |
| `STATE_NOT_READY` | Không có đúng GameState của ca |
| `ROUND_ACTIVE` | Không cho mở chồng một lượt đang chạy |
| `NOT_ENOUGH_PARTICIPANTS` | Chưa đủ hai controller/player-state hợp lệ |
| `ROUND_ID_EXHAUSTED` | Không tăng mã lượt vượt miền int32 |
| `NOT_ACTIVE` | Chưa mở hoặc đã đóng lượt |
| `ROUND_MISMATCH` | Yêu cầu mang mã lượt khác hiện tại |
| `PLAYER_NOT_CONNECTED` | Controller không thuộc danh sách đăng ký hiện hành |
| `NOT_IN_ROUND` | Người vào sau thời điểm chốt lượt |
| `UNKNOWN_STATION` | Mã trạm ngoài ba lựa chọn |
| `DUPLICATE_STATION` | Người đó đã được ghi nhận ở trạm này |

Mã lỗi phục vụ ca học tập, không tự chuyển tới client.

## 5. Luồng đọc và ghi

```mermaid
flowchart TD
    A["Điều phối viên server gọi API"] --> B{"Có authority và đúng GameState?"}
    B -- Không --> X["Trả lỗi và không sửa"]
    B -- Có --> C{"Mở lượt hay ghi trạm?"}
    C -- Mở lượt --> D{"Lượt cũ đã đóng và đủ hai người?"}
    D -- Không --> X
    D -- Có --> E["Tăng RoundId và reset người tham gia"]
    E --> F["Công bố snapshot Active trên GameState"]
    C -- Ghi trạm --> G{"Active và đúng RoundId?"}
    G -- Không --> X
    G -- Có --> H{"Controller đăng ký và người thuộc lượt?"}
    H -- Không --> X
    H -- Có --> I{"Trạm hợp lệ và chưa có bit?"}
    I -- Không --> X
    I -- Có --> J["Bật bit trong PlayerState"]
    J --> K["Tăng tổng trong GameState"]
    K --> L{"Đủ mục tiêu?"}
    L -- Có --> M["Công bố Finished"]
    L -- Không --> F
    M --> N["Client đọc snapshot để trình bày"]
    F --> N
```

Mũi tên tới client là luồng dữ liệu khái niệm, không phải một RPC được định nghĩa trong code. Mẫu không gửi sự kiện “cộng một điểm” tới từng máy để mọi máy tự cộng; nó công bố trạng thái hiện tại.

## 6. Sản phẩm mẫu: lượt xác nhận của phòng triển lãm

### 6.1. Chuẩn bị tích hợp

Dùng một project Unreal Engine 5 có module C++ tên minh họa `GalleryRoundLab`. Macro export là `GALLERYROUNDLAB_API`; đổi nó sang macro module thật nếu project của bạn có tên khác. Header generated phải đúng tên và đứng cuối các include.

Hai file dưới đủ để định nghĩa ba lớp của ca. Chúng không thay thế file module chính hoặc Target/Build đã do Unreal tạo. Trong `GalleryRoundLab.Build.cs` hiện có, phần dependency cần bao gồm:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Không cần online subsystem, UMG hoặc asset bên ngoài để quan sát getters. Mẫu không có RPC nên không thêm module mạng chỉ vì xuất hiện từ “multiplayer”. `Net/UnrealNetwork.h` thuộc Engine trong trường hợp này.

### 6.2. GalleryRoundFramework.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "GameFramework/GameStateBase.h"
#include "GameFramework/PlayerState.h"
#include "GalleryRoundFramework.generated.h"

class APlayerController;
class AGalleryRoundMode;

UENUM(BlueprintType)
enum class EGalleryRoundPhase : uint8
{
    Waiting,
    Active,
    Finished
};

USTRUCT(BlueprintType)
struct GALLERYROUNDLAB_API FGalleryRoundView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly)
    EGalleryRoundPhase Phase = EGalleryRoundPhase::Waiting;

    UPROPERTY(BlueprintReadOnly)
    int32 AcceptedTotal = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 TargetTotal = 4;
};

USTRUCT(BlueprintType)
struct GALLERYROUNDLAB_API FGalleryLearnerView
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    int32 RoundId = 0;

    UPROPERTY(BlueprintReadOnly)
    int32 StationMask = 0;
};

UCLASS()
class GALLERYROUNDLAB_API AGalleryRoundState : public AGameStateBase
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintPure, Category = "Gallery|Read")
    FGalleryRoundView ReadRound() const { return RoundView; }

    virtual void GetLifetimeReplicatedProps(
        TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    friend class AGalleryRoundMode;

    UPROPERTY(Replicated)
    FGalleryRoundView RoundView;
};

UCLASS()
class GALLERYROUNDLAB_API AGalleryLearnerState : public APlayerState
{
    GENERATED_BODY()

public:
    UFUNCTION(BlueprintPure, Category = "Gallery|Read")
    FGalleryLearnerView ReadLearner() const { return LearnerView; }

    UFUNCTION(BlueprintPure, Category = "Gallery|Read")
    int32 ReadAcceptedStationCount() const;

    virtual void GetLifetimeReplicatedProps(
        TArray<FLifetimeProperty>& OutLifetimeProps) const override;

private:
    friend class AGalleryRoundMode;

    UPROPERTY(Replicated)
    FGalleryLearnerView LearnerView;
};

UCLASS()
class GALLERYROUNDLAB_API AGalleryRoundMode : public AGameModeBase
{
    GENERATED_BODY()

public:
    AGalleryRoundMode();

    virtual void PostLogin(APlayerController* NewPlayer) override;
    virtual void Logout(AController* Exiting) override;

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Rules")
    bool TryBeginRound(FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Rules")
    bool TryAcceptStation(
        APlayerController* Participant,
        int32 ExpectedRoundId,
        FName StationId,
        FString& OutError);

    UFUNCTION(BlueprintCallable, BlueprintAuthorityOnly,
        Category = "Gallery|Rules")
    bool TryFinishRound(FString& OutError);

private:
    void PruneConnections();
    bool IsRegistered(APlayerController* Participant) const;
    static int32 StationBit(FName StationId);

    TArray<TWeakObjectPtr<APlayerController>> Connections;
};
```

PlayerState trả số trạm bằng cách đếm ba bit, không lưu thêm một biến count có thể lệch khỏi mask. GameState lại giữ tổng nhận của lượt vì tổng đó có ý nghĩa kể cả khi một người đã rời phòng.

`BlueprintAuthorityOnly` giúp biểu đạt ý định của node Blueprint. Code vẫn kiểm tra `HasAuthority()` trong từng thao tác thay đổi. Đừng coi metadata là một RPC hoặc một hàng rào thay thế cho kiểm tra của hàm C++.

### 6.3. GalleryRoundFramework.cpp

```cpp
#include "GalleryRoundFramework.h"

#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Net/UnrealNetwork.h"

void AGalleryRoundState::GetLifetimeReplicatedProps(
    TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AGalleryRoundState, RoundView);
}

int32 AGalleryLearnerState::ReadAcceptedStationCount() const
{
    const int32 Mask = LearnerView.StationMask;
    return ((Mask & 1) != 0 ? 1 : 0)
        + ((Mask & 2) != 0 ? 1 : 0)
        + ((Mask & 4) != 0 ? 1 : 0);
}

void AGalleryLearnerState::GetLifetimeReplicatedProps(
    TArray<FLifetimeProperty>& OutLifetimeProps) const
{
    Super::GetLifetimeReplicatedProps(OutLifetimeProps);
    DOREPLIFETIME(AGalleryLearnerState, LearnerView);
}

AGalleryRoundMode::AGalleryRoundMode()
{
    GameStateClass = AGalleryRoundState::StaticClass();
    PlayerStateClass = AGalleryLearnerState::StaticClass();
}

void AGalleryRoundMode::PruneConnections()
{
    Connections.RemoveAll(
        [](const TWeakObjectPtr<APlayerController>& Entry)
        {
            APlayerController* PC = Entry.Get();
            return !IsValid(PC)
                || !IsValid(PC->GetPlayerState<AGalleryLearnerState>());
        });
}

bool AGalleryRoundMode::IsRegistered(
    APlayerController* Participant) const
{
    for (const TWeakObjectPtr<APlayerController>& Entry : Connections)
    {
        if (Entry.Get() == Participant)
        {
            return true;
        }
    }
    return false;
}

void AGalleryRoundMode::PostLogin(APlayerController* NewPlayer)
{
    Super::PostLogin(NewPlayer);

    if (!HasAuthority() || !IsValid(NewPlayer))
    {
        return;
    }

    PruneConnections();

    AGalleryLearnerState* PS =
        NewPlayer->GetPlayerState<AGalleryLearnerState>();

    if (!IsValid(PS))
    {
        UE_LOG(LogTemp, Error,
            TEXT("[GalleryRound] Unexpected PlayerState class"));
        return;
    }

    if (!IsRegistered(NewPlayer))
    {
        Connections.Add(TWeakObjectPtr<APlayerController>(NewPlayer));
    }

    // A newly connected player waits for the next round.
    PS->LearnerView = FGalleryLearnerView{};
    PS->ForceNetUpdate();
}

void AGalleryRoundMode::Logout(AController* Exiting)
{
    Connections.RemoveAll(
        [Exiting](const TWeakObjectPtr<APlayerController>& Entry)
        {
            APlayerController* PC = Entry.Get();
            return !IsValid(PC) || PC == Exiting;
        });

    // Accepted contributions are intentionally not subtracted.
    Super::Logout(Exiting);
}

int32 AGalleryRoundMode::StationBit(FName StationId)
{
    if (StationId == FName(TEXT("GLASS")))   { return 1; }
    if (StationId == FName(TEXT("TEXTILE"))) { return 2; }
    if (StationId == FName(TEXT("CERAMIC"))) { return 4; }
    return 0;
}

bool AGalleryRoundMode::TryBeginRound(FString& OutError)
{
    OutError.Reset();

    if (!HasAuthority())
    {
        OutError = TEXT("NOT_AUTHORITY");
        return false;
    }

    AGalleryRoundState* GS = GetGameState<AGalleryRoundState>();
    if (!IsValid(GS))
    {
        OutError = TEXT("STATE_NOT_READY");
        return false;
    }

    if (GS->RoundView.Phase == EGalleryRoundPhase::Active)
    {
        OutError = TEXT("ROUND_ACTIVE");
        return false;
    }

    PruneConnections();

    TArray<AGalleryLearnerState*> Participants;
    for (const TWeakObjectPtr<APlayerController>& Entry : Connections)
    {
        APlayerController* PC = Entry.Get();
        if (!IsValid(PC))
        {
            continue;
        }

        AGalleryLearnerState* PS =
            PC->GetPlayerState<AGalleryLearnerState>();

        if (IsValid(PS))
        {
            Participants.AddUnique(PS);
        }
    }

    if (Participants.Num() < 2)
    {
        OutError = TEXT("NOT_ENOUGH_PARTICIPANTS");
        return false;
    }

    if (GS->RoundView.RoundId == MAX_int32)
    {
        OutError = TEXT("ROUND_ID_EXHAUSTED");
        return false;
    }

    FGalleryRoundView Next;
    Next.RoundId = GS->RoundView.RoundId + 1;
    Next.Phase = EGalleryRoundPhase::Active;
    Next.AcceptedTotal = 0;
    Next.TargetTotal = 4;

    for (AGalleryLearnerState* PS : Participants)
    {
        PS->LearnerView.RoundId = Next.RoundId;
        PS->LearnerView.StationMask = 0;
        PS->ForceNetUpdate();
    }

    GS->RoundView = Next;
    GS->ForceNetUpdate();
    return true;
}

bool AGalleryRoundMode::TryAcceptStation(
    APlayerController* Participant,
    int32 ExpectedRoundId,
    FName StationId,
    FString& OutError)
{
    OutError.Reset();

    if (!HasAuthority())
    {
        OutError = TEXT("NOT_AUTHORITY");
        return false;
    }

    AGalleryRoundState* GS = GetGameState<AGalleryRoundState>();
    if (!IsValid(GS))
    {
        OutError = TEXT("STATE_NOT_READY");
        return false;
    }

    if (GS->RoundView.Phase != EGalleryRoundPhase::Active)
    {
        OutError = TEXT("NOT_ACTIVE");
        return false;
    }

    if (ExpectedRoundId != GS->RoundView.RoundId)
    {
        OutError = TEXT("ROUND_MISMATCH");
        return false;
    }

    PruneConnections();

    if (!IsValid(Participant) || !IsRegistered(Participant))
    {
        OutError = TEXT("PLAYER_NOT_CONNECTED");
        return false;
    }

    AGalleryLearnerState* PS =
        Participant->GetPlayerState<AGalleryLearnerState>();

    if (!IsValid(PS)
        || PS->LearnerView.RoundId != GS->RoundView.RoundId)
    {
        OutError = TEXT("NOT_IN_ROUND");
        return false;
    }

    const int32 Bit = StationBit(StationId);
    if (Bit == 0)
    {
        OutError = TEXT("UNKNOWN_STATION");
        return false;
    }

    if ((PS->LearnerView.StationMask & Bit) != 0)
    {
        OutError = TEXT("DUPLICATE_STATION");
        return false;
    }

    // No callbacks or asynchronous work between validation and mutation.
    PS->LearnerView.StationMask |= Bit;
    ++GS->RoundView.AcceptedTotal;

    if (GS->RoundView.AcceptedTotal >= GS->RoundView.TargetTotal)
    {
        GS->RoundView.Phase = EGalleryRoundPhase::Finished;
    }

    PS->ForceNetUpdate();
    GS->ForceNetUpdate();
    return true;
}

bool AGalleryRoundMode::TryFinishRound(FString& OutError)
{
    OutError.Reset();

    if (!HasAuthority())
    {
        OutError = TEXT("NOT_AUTHORITY");
        return false;
    }

    AGalleryRoundState* GS = GetGameState<AGalleryRoundState>();
    if (!IsValid(GS))
    {
        OutError = TEXT("STATE_NOT_READY");
        return false;
    }

    if (GS->RoundView.Phase != EGalleryRoundPhase::Active)
    {
        OutError = TEXT("NOT_ACTIVE");
        return false;
    }

    GS->RoundView.Phase = EGalleryRoundPhase::Finished;
    GS->ForceNetUpdate();
    return true;
}
```

### 6.4. Đọc mã theo thứ tự trách nhiệm

Constructor chỉ đặt lớp trợ giúp, không bắt đầu lượt và không giả định đã có người chơi. Framework sẽ tạo các instance theo quy trình của nó. Chỉ tạo Blueprint con của GameMode và chọn đúng lớp; không kéo một GameState thứ hai vào level để “cho client nhìn thấy”.

`PostLogin` gọi Super rồi đăng ký controller có PlayerState đúng kiểu. Epic mô tả đây là mốc sau login thành công và là nơi đầu tiên phù hợp để gọi replicated function trên PlayerController; mẫu chỉ dùng nó để thiết lập dữ liệu server-local, không gọi RPC. [AGameModeBase::PostLogin](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AGameModeBase/PostLogin)

`Connections` là danh sách phục vụ điều phối của riêng mẫu, không phải thay thế danh sách network connection của engine. Nó không chứa quyền sở hữu bộ nhớ đối với Controller. Khi kết thúc kết nối bình thường, `Logout` xóa mục tương ứng trước khi gọi Super. Trước khi mở hoặc ghi lượt, ta còn loại weak entry không còn dùng được.

`TryBeginRound` thu đủ đối tượng hợp lệ trước khi sửa dữ liệu. Nếu thiếu người, lỗi được trả trước mọi reset. Sau khi các cổng đạt, đoạn cập nhật đồng bộ trên game thread không gọi callback tùy biến hoặc công việc bất đồng bộ. Thay đổi giả định ấy đòi hỏi thiết kế lại việc kiểm tra, không chỉ chèn một delegate giữa hai dòng.

`TryAcceptStation` không hỏi “client đã tự cộng bao nhiêu”. Caller server-local chỉ cung cấp người, mã lượt dự kiến và mã trạm; luật quyết định bit mới và tăng tổng đúng một. `TryFinishRound` là đường điều phối dừng sớm, không sửa tổng để giả rằng nhóm đã đủ bốn xác nhận.

### 6.5. Điều code cố ý không chứng minh

- `ForceNetUpdate` không có nghĩa mọi client đã nhận và dựng xong widget ngay sau khi hàm trả về.
- `RoundView` và `LearnerView` là hai property trên hai Actor khác nhau, không có giao dịch mạng xuyên Actor.
- True trên server không chứng minh người thật đã đứng ở trạm.
- Tham số controller chỉ an toàn trong đường điều phối tin cậy đã mô tả. Mẫu không cho client chọn controller tùy ý qua RPC.
- `RoundId` chỉ tăng trong vòng đời GameState này; không phải mã toàn cục duy nhất qua mọi server hoặc sau khởi động lại.
- Không có lưu file, phục hồi sau mất điện, copy PlayerState qua travel, hoặc phục hồi tiến độ người vừa đăng nhập lại.

Với property replication của mẫu, code dùng khai báo `Replicated` và đăng ký `DOREPLIFETIME` cùng lời gọi Super. Đây là mẫu cấu hình rõ ràng theo tài liệu UE 5.6, không phải tuyên bố mọi phiên bản tương lai đều có cùng cơ chế mặc định. [Replicate Actor Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6)

### 6.6. Bàn giao sản phẩm và các nhánh dừng

Sản phẩm đầu-cuối gồm hai tệp C++ trên, dependency của module hiện có, `BP_GalleryRoundMode`, map `L_GalleryRoundRoles`, driver server-local ở mục 7.2 và phiếu đối chiếu mục 8. Đầu vào baseline là đúng hai người A/B đã đăng ký, ba trạm GLASS/TEXTILE/CERAMIC và mục tiêu 4. Đầu ra cần thu là snapshot cùng bool/mã lỗi của S0–S9 trên server; remote là một nhóm chứng cứ riêng, không phải một bản sao bắt buộc của mọi dòng log server.

Bốn lựa chọn sau phải được giữ cùng nhau khi sửa sản phẩm:

1. **Luật tập trung, dữ liệu công bố tách lớp:** GameMode kiểm tra rồi sửa snapshot của GameState/PlayerState, còn getter chỉ trả bản sao. Nhờ đó UI không cần biết cách cộng mask; đổi cách trình bày không đổi điều kiện nhận trạm. Đổi lại, sản phẩm thật vẫn cần một đường tương tác đưa yêu cầu tới server đúng chủ thể, ngoài driver của bài.
2. **Mã lượt nằm ở cả hai loại snapshot:** cổng ghi từ chối thế hệ cũ, còn cổng đọc không ghép mask cũ vào tổng mới. Hai công dụng bổ sung cho nhau, không thay nhau và không biến replication thành một transaction xuyên Actor.
3. **Tập tham gia được chốt lúc Begin:** PostLogin cập nhật danh sách kết nối nhưng không tự nhận người mới vào lượt đang Active. Chính sách này giữ rõ mẫu số của lượt; đổi lại, UI phải cho người vào muộn biết họ đang chờ lượt kế tiếp thay vì hiện một nút đóng góp không có hiệu lực.
4. **Tổng là lịch sử đã nhận, không là phép cộng danh sách hiện tại:** Logout bỏ quyền gửi của controller nhưng không trừ đóng góp. Vì thế không dựng lại tổng từ PlayerArray sau mỗi refresh. Muốn bảng lịch sử người đã rời cần dữ liệu riêng, không kéo dài quyền điều khiển của một controller cũ.

**Ngoại lệ và cổng dừng:** Khi chỉ có một người, Begin trả `NOT_ENOUGH_PARTICIPANTS` trước khi reset bất kỳ mask nào; giữ snapshot trước/sau để chứng minh không mở nửa lượt. Khi sai GameState hoặc PlayerState, dừng ca tích hợp, đối chiếu runtime class với Blueprint defaults/map override, không nới cast hoặc tạo một state thủ công để đi tiếp. Nếu hết ngân sách chờ của driver, ghi “chưa bắt đầu được ca”, không ghi luật PASS hay kết luận replication FAIL.

Đối với lượt đã mở, yêu cầu sai trạm hoặc trùng trạm trả lỗi và giữ dữ liệu; dừng sớm lại là thao tác hợp lệ làm Phase thành Finished nhưng không nâng tổng lên mục tiêu. Các đường này không cùng một kiểu thất bại. Bảng mục 8 giữ từng oracle riêng; chưa có bằng chứng ở đây rằng bất kỳ nhánh nào đã được chạy trong Unreal.

## 7. Tích hợp vào level mà không trộn với input mạng

### 7.1. Chọn đúng lớp trong editor

1. Thêm hai file vào đúng module và đổi macro export nếu cần.
2. Build bằng quy trình C++ thông thường của project. Nếu có lỗi UHT hoặc compiler, lưu lỗi đầu tiên và dừng ca tại đây.
3. Tạo Blueprint con `BP_GalleryRoundMode` từ `AGalleryRoundMode`.
4. Kiểm tra Class Defaults: GameState Class là `GalleryRoundState`, PlayerState Class là `GalleryLearnerState`. Constructor đã đặt chúng, nhưng Blueprint cũ có thể giữ giá trị override.
5. Tạo map thử `L_GalleryRoundRoles` và đặt GameMode Override về Blueprint vừa tạo.
6. Chuẩn bị PlayerStart và một Pawn/camera phù hợp project để các cửa sổ dễ phân biệt. Đó chỉ là lớp trình bày; không gắn luật xác nhận vào Pawn.
7. Không đặt thêm GameMode, GameState hoặc PlayerState thủ công vào level.

Khi runtime báo không cast được GameState/PlayerState, trước hết đối chiếu lớp thực của instance với cấu hình map. Không đổi cast sang một lớp quá rộng chỉ để bỏ qua triệu chứng sai cấu hình.

Tùy chọn map và World Settings có thể ghi đè GameMode mặc định; ghi cấu hình map thực của ca. [AGameModeBase API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase?application_version=5.5)

### 7.2. Driver Blueprint chỉ trên server

Để kiểm tra phân công trách nhiệm, ta không cần dựng một UI tương tác qua mạng ngay. Tạo logic thử trong **Level Blueprint của map riêng**, chạy trên nhánh Authority:

- Biến `bBaselineStarted`, mặc định false.
- Biến `Attempts` kiểu integer, mặc định 0.
- Biến tham chiếu `A`, `B` kiểu PlayerController.
- Custom Event `TryRunBaseline`.
- Một timer có chu kỳ 0,25 giây để gọi custom event trong tối đa 40 lần; clear timer khi đã bắt đầu hoặc khi có lỗi khác ngoài thiếu người.

Quy trình node của custom event:

```text
TryRunBaseline
  -> Switch Has Authority
     Remote: return, không gọi API luật
     Authority:
       nếu bBaselineStarted: return
       Attempts += 1
       Get Game Mode -> Cast GalleryRoundMode
       nếu cast lỗi: ghi lỗi cấu hình, clear timer, return
       Get All Actors Of Class PlayerController
       giữ những controller có PlayerState kiểu GalleryLearnerState hợp lệ
       nếu chưa đúng 2 controller: chờ lần sau; hết 40 lần thì dừng NOT RUN
       gán hai tham chiếu vào A và B; ghi PlayerId thật của từng nhãn
       TryBeginRound
       nếu false:
          OutError == NOT_ENOUGH_PARTICIPANTS: chờ lần sau
          lỗi khác: clear timer và dừng
       nếu true:
          bBaselineStarted = true
          clear timer
          chạy lần lượt chuỗi thao tác tại mục 8.1
```

Đây là công thức node để người học tạo driver, không phải graph Blueprint đã được cung cấp trong project. Có giới hạn chờ để một cấu hình thiếu người không chạy mãi. Chu kỳ timer chỉ giúp chờ readiness của fixture; nó **không phải** thời hạn bảo đảm replication đã đến client.

Thứ tự `Get All Actors Of Class` không phải định danh bền vững. Trong một phiên thử, driver giữ A/B lấy được rồi dùng chính các tham chiếu ấy cho cả chuỗi; ghi `PlayerId` để biết nhãn nào thuộc instance nào. Không đặt quy tắc sản phẩm “phần tử 0 luôn là host”. Nếu có hơn hai controller, dừng baseline và điều chỉnh cấu hình, không âm thầm bỏ người thứ ba.

Sau mỗi lời gọi, driver ghi:

```text
CaseId / thao tác / bool / OutError
GameState: RoundId / Phase / AcceptedTotal / TargetTotal
A: PlayerId / Learner.RoundId / StationMask / AcceptedStationCount
B: PlayerId / Learner.RoundId / StationMask / AcceptedStationCount
```

Dòng trên là **định dạng cần thu**, không phải log đã chạy. Khi thực hiện chuỗi trong một event server đồng bộ, mọi snapshot server được lấy ngay sau lời gọi. Không dùng snapshot client để quyết định có nên chạy lời gọi tiếp theo trên server.

### 7.3. Quan sát ở client

Ở mỗi cửa sổ client, nhánh Remote của Level Blueprint có thể dựng một bảng debug đơn giản:

1. Lấy GameState của World, cast sang `GalleryRoundState`.
2. Nếu chưa có, hiển thị “đang nhận trạng thái chung”, không tự tạo một GameState khác.
3. Đọc `ReadRound` để hiện mã lượt, giai đoạn và tổng.
4. Duyệt `PlayerArray` của GameState để đọc những PlayerState đúng kiểu; không giả định mỗi chỉ số là cùng một người giữa hai máy.
5. Gắn hàng với PlayerId của phiên thử; đọc `ReadLearner`.
6. Chỉ ghép tiến độ vào lượt khi hai `RoundId` bằng nhau. Nếu không, ghi “chưa khớp lượt”.
7. Dùng thao tác refresh chủ động hoặc timer cục bộ để đọc lại. Driver này không chứa RepNotify nên không có event tự bind cho widget.

Có thể dùng Print String vào log hoặc widget riêng để xem dữ liệu. Tạo widget không phải điều kiện của tính đúng luật; việc thấy text đẹp cũng không thay cho bảng kiểm server.

Driver baseline chạy cả S0–S9 trong một event server. Vì thế remote có thể chỉ nhìn thấy trạng thái cuối lượt 2 Active tổng 0, không lần lượt nhìn thấy lượt 1 Finished. Muốn quan sát một mốc cụ thể ở client, chạy ca riêng dừng tại mốc đó rồi thu snapshot; không thêm yêu cầu rằng property replication phải phát lại từng trạng thái trung gian.

PlayerArray không phải sổ lịch sử đóng góp. Điều kiện tham gia của mẫu dựa trên đăng ký server và RoundId, không dựa trên vị trí hàng UI.

### 7.4. Môi trường thử tối thiểu

Bắt đầu bằng hai người trong PIE kiểu listen server để xem nhánh host và remote. Sau đó có thể thử dedicated server với hai client; máy dedicated không phải một người tham gia. Ghi rõ NetMode của từng cửa sổ, số người và cách chạy editor. Tài liệu Epic hướng dẫn các lựa chọn số người, cửa sổ và server trong **Testing Multiplayer**. [Testing Multiplayer, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/testing-multiplayer-in-unreal-engine?application_version=5.6)

Không suy từ một cửa sổ host rằng remote client cũng có GameMode. Host có World authority của server; phải có ít nhất một cửa sổ remote riêng để nhìn rõ khác biệt.

Chưa kiểm chứng packaged build hoặc dedicated target; cần ca riêng trước khi nhận hỗ trợ.

## 8. Bảng đối chiếu đầu-cuối

### 8.1. Baseline hai người A và B

Điều kiện đầu: map mới, hai người đã PostLogin và có PlayerState đúng kiểu. Tên A/B chỉ là nhãn trong driver. Mã lượt ban đầu là 0.

Tất cả hàng trong bảng dưới là **kết quả kỳ vọng trên server**, chưa phải quan sát đã thu:

| Bước | Lời gọi | Kết quả kỳ vọng | Tổng / Phase | Mask A / B |
|---|---|---|---|---|
| S0 | Chưa mở lượt | RoundId 0 | 0 / Waiting | 0 / 0 |
| S1 | Begin | true, OutError rỗng, RoundId 1 | 0 / Active | 0 / 0 |
| S2 | A, lượt 1, GLASS | true | 1 / Active | 1 / 0 |
| S3 | A, lượt 1, GLASS lần nữa | false, DUPLICATE_STATION | 1 / Active | 1 / 0 |
| S4 | B, lượt 1, GLASS | true | 2 / Active | 1 / 1 |
| S5 | A, lượt 1, TEXTILE | true | 3 / Active | 3 / 1 |
| S6 | B, lượt 1, CERAMIC | true | 4 / Finished | 3 / 5 |
| S7 | A, lượt 1, CERAMIC | false, NOT_ACTIVE | 4 / Finished | 3 / 5 |
| S8 | Begin lần mới | true, RoundId 2 | 0 / Active | 0 / 0 |
| S9 | A, ExpectedRoundId 1, GLASS | false, ROUND_MISMATCH | 0 / Active | 0 / 0 |

Các bit `1`, `2` và `4` tương ứng với GLASS, TEXTILE và CERAMIC. Mask `3` có hai bit đầu; mask `5` có bit đầu và bit thứ ba. Không diễn giải mask `5` là “năm trạm”.

S3 không tăng tổng. S7 khác S3: lượt đã đóng nên cổng phase chặn trước khi xem trạm đã trùng chưa. Mã lỗi có thứ tự ưu tiên theo code; không viết test đòi mọi nguyên nhân tiềm năng phải cùng được trả về.

S8 chứng minh reset **cùng World** theo API mẫu. Nó không chứng minh dữ liệu được chuyển map hoặc tồn tại sau khởi động lại ứng dụng.

### 8.2. Người vào muộn

Chạy một phiên riêng:

1. A và B mở lượt 1.
2. A xác nhận GLASS; tổng kỳ vọng là 1.
3. C tham gia; `PostLogin` cho C snapshot mặc định `RoundId=0, Mask=0`.
4. Điều phối viên server gọi xác nhận cho C với ExpectedRoundId 1.
5. Kỳ vọng false, `NOT_IN_ROUND`; tổng và A/B không đổi.
6. Điều phối viên đóng lượt sớm rồi mở lượt 2.
7. C nay thuộc tập được nhận; xác nhận GLASS của C trong lượt 2 được phép nếu các điều kiện khác đạt.

Không reset GameState khi người mới vào. Một dòng `GameState = default` trong PostLogin có thể phá tiến độ của cả phòng chỉ vì có thêm một người xem.

Để thu bằng chứng join muộn, cần cấu hình môi trường cho client kết nối sau khi lượt đã mở. Nếu chỉ khởi chạy ba client đồng thời, bạn chưa thử đúng ca này. Không ghi PASS cho “late join” chỉ vì có ba cửa sổ.

### 8.3. Người rời đi

Chạy ca độc lập, bắt đầu lượt mới với A/B:

- A xác nhận GLASS và TEXTILE: tổng 2, mask A=3.
- A rời phòng qua đường logout bình thường.
- Tổng chung kỳ vọng vẫn là 2.
- B vẫn có thể xác nhận GLASS rồi CERAMIC để đưa tổng tới 4.
- UI không còn thấy A trong danh sách hiện hành không được tự sửa tổng về 0 hoặc 2 theo phép cộng những hàng còn lại.

Trường hợp khác: A đã có ba xác nhận, B rời đi trước khi đóng góp. Tổng còn 3, A không còn trạm mới. Hợp đồng mẫu không hủy tự động, nên lượt có thể ở Active chờ điều phối viên dừng. Đây là bằng chứng về **hạn chế thiết kế đã công bố**, không phải lỗi cần chữa bằng cách nhận lại một trạm trùng.

Ca rời đột ngột chỉ được xét sau khi lifecycle xử lý kết nối; bài không đặt thời hạn phát hiện disconnect.

### 8.4. Ca biên cần chạy riêng

| Ca | Setup riêng | Kết quả kỳ vọng |
|---|---|---|
| Chỉ một người | World mới, một controller đã đăng ký | Begin bị từ chối, không reset dữ liệu |
| Mở chồng | Lượt đang Active | ROUND_ACTIVE, mã lượt không tăng |
| Mã trạm không biết | Active, đúng người và mã lượt | UNKNOWN_STATION, tổng/mask không đổi |
| Mã lượt cũ | Active lượt 2, yêu cầu lượt 1 | ROUND_MISMATCH, không ghi |
| Người vào muộn | C vào sau khi mở | NOT_IN_ROUND cho C |
| Dừng sớm | Active tổng 1, gọi Finish | Finished tổng vẫn 1 |
| Đóng lại | Đã Finished | NOT_ACTIVE, tổng giữ nguyên |
| Sai lớp GameState | Map thử riêng có cấu hình lệch | STATE_NOT_READY, dừng tích hợp để sửa cấu hình |

Đừng đổi lớp GameState của ca baseline rồi cộng kết quả đó vào một chuỗi trước đó. Mỗi hàng “setup riêng” phải có fixture riêng hoặc một lần reset được mô tả rõ.

`FName` là kiểu tên của Unreal; mã mẫu so sánh bằng `FName`, không bằng byte chuỗi có phân biệt chữ hoa/thường. Nếu sản phẩm cần mã trạm nghiêm ngặt theo một định dạng văn bản bên ngoài, hãy định nghĩa validation ở biên đó. Không dùng bài này làm bằng chứng đã kiểm tra một giao thức nhập liệu tùy ý.

### 8.5. Phiếu bằng chứng tối thiểu

| Cổng nghiệm thu | Cần ghi gì | Trạng thái của bài |
|---|---|---|
| Cấu hình lớp | Engine patch, module, map, GameMode/GameState/PlayerState thực | CHƯA CHẠY |
| Build/UHT | Lệnh hoặc thao tác build và lỗi đầu tiên nếu có | CHƯA CHẠY |
| Luật baseline | S0–S9, bool, mã lỗi, snapshot ngay sau mỗi bước trên server | CHƯA CHẠY |
| Trình bày remote | Vai trò cửa sổ, RoundId/phase/tổng và snapshot khớp lượt | CHƯA CHẠY |
| Vào muộn/rời đi | Bước lifecycle thực và kết quả đúng ca riêng | CHƯA CHẠY |
| Chạy lại | Phiên mới không dùng tham chiếu A/B từ phiên cũ | CHƯA CHẠY |

Nếu build chưa đạt, các cổng runtime vẫn để CHƯA CHẠY. Nếu server đã đúng nhưng client chưa hiển thị, lưu hai nhóm bằng chứng riêng trước khi kết luận nguyên nhân. Không sửa expected để khớp một UI đang đọc nhầm World hoặc một cached PlayerState của phiên trước.

### 8.6. Cách đóng hồ sơ mà không phóng đại bằng chứng

Mỗi phiên thử cần ghi engine patch/build đầy đủ, target/configuration, map, runtime class thực và NetMode của từng cửa sổ. Gắn snapshot với case ID và nhãn A/B của đúng phiên; không dùng tham chiếu từ lượt PIE cũ. Sáu cổng mục 8.5 hiện đều là CHƯA CHẠY, kể cả khi đã rà soát logic bằng cách đọc source.

- Build/UHT không đạt: lưu lỗi đầu tiên, giữ mọi cổng cần runtime ở CHƯA CHẠY và dừng trước PIE.
- Baseline chưa có đủ người hoặc chưa gắn được nhãn đúng: chưa thu được S0–S9, không điền bảng bằng giá trị kỳ vọng.
- Server đạt nhưng remote chỉ thấy lượt 2: có thể phù hợp với cách driver chạy đồng bộ; muốn kiểm chứng mốc lượt 1 phải dùng ca riêng dừng ở mốc đó. Không sửa thuật toán luật chỉ để ép phát mọi trạng thái trung gian.
- Muốn nhận late join hoặc logout đạt: lưu bước kết nối/rời thực tế cùng snapshot trước/sau, không thay bằng việc khởi chạy nhiều cửa sổ đồng thời.
- Muốn nhận chuyển map hoặc reconnect đạt: cần hợp đồng và ca khác vì fixture này chưa triển khai chúng; không suy từ việc PlayerState còn có getter.

Khi một oracle lệch, giữ FAIL tại bước đầu lệch và các điều kiện đã dùng. Chỉ đọc source, một bool true hoặc một lệnh ForceNetUpdate chưa là bằng chứng cho cả sáu cổng.

## 9. Vì sao chọn cách chia này?

### 9.1. GameMode làm trọng tài, không làm bảng thông báo

Cổng luật tập trung ở một chỗ giúp reviewer thấy điều kiện đổi trạng thái. UI không phải hỏi một Pawn bất kỳ xem trận đã xong chưa. Đánh đổi là mọi đầu vào sản phẩm phải được đưa tới đường luật thích hợp; chuyển biến sang GameMode không tự hoàn thành luồng tương tác từ người chơi.

Khi thêm một trạm vật lý trong level, Actor trạm nên phát hiện sự kiện phù hợp trên server và gọi luật. Nó không tự cộng tổng ở cả client lẫn server. Phần kiểm tra vị trí, tương tác và cooldown phải được định nghĩa thêm nếu cần.

### 9.2. Ba lựa chọn về dữ liệu và vòng đời

| Lựa chọn | Lý do trong ca này | Giới hạn phải giữ |
|---|---|---|
| Snapshot công khai, không phát lệnh cộng cho UI | Người vào muộn có thể đọc kết quả hiện hành | Không hứa thấy mọi tổng trung gian hoặc có lịch sử đóng góp |
| Mask theo người nằm ở PlayerState, không ở Pawn | Dữ liệu người được tách khỏi hình đại diện | Không tự chứng minh respawn/travel/reconnect giữ đúng dữ liệu |
| RoundId ở trạng thái chung và trạng thái người | Phát hiện yêu cầu cũ và tránh ghép lệch lượt | Không phải định danh toàn cục hoặc khóa xác thực |
| Không trừ đóng góp khi người rời | Tổng có nghĩa là những xác nhận đã được nhận trong lượt | Muốn audit người đã rời cần mô hình lịch sử riêng |

Chính sách phải đồng bộ giữa luật, UI và test. Một sản phẩm có thể chọn hủy lượt khi thiếu người, nhưng không được để Logout tự suy ra một luật khác với bảng tiến độ. Mã int32 cũng có cổng chặn tràn; không để lượt mới quay về mã cũ rồi nhận nhầm yêu cầu.

### 9.3. Dừng thủ công không giả thắng

`Finished` trong mẫu chỉ nói lượt đã kết thúc, gồm đủ mục tiêu hoặc điều phối viên dừng sớm. Vì vậy UI không nên dịch mọi `Finished` thành “chúc mừng hoàn thành”. Muốn phân biệt, đọc tổng so với mục tiêu hoặc thêm enum lý do kết thúc.

Đây là ngoại lệ quan trọng khi mở rộng: nếu có nhiều lý do kết thúc với phần thưởng khác nhau, enum riêng `CompletionReason` sẽ rõ hơn việc suy luận khắp UI. Chưa có phần thưởng hoặc giao dịch tiền trong fixture này.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân / hệ quả | Cách sửa trong ca này |
|---|---|---|
| Host đọc được tổng qua GameMode, remote thì null | Dùng chủ thể chỉ có trên server làm nguồn hiển thị | Remote đọc GalleryRoundState; giữ GameMode ở đường luật |
| Mỗi widget tự cộng khi bấm nút | Dữ liệu trình bày bị dùng làm dữ liệu quyết định; hai cửa sổ lệch nhau | Widget chỉ đọc snapshot; server xét và cập nhật trạng thái |
| Ghi mask trên Pawn | Trạng thái người bị gắn vào hình đại diện có thể thay | Chuyển mask phiên sang PlayerState, thiết kế reset riêng |
| Lấy PlayerArray[0] làm người A ở mọi máy | Thứ tự không phải khóa nhận diện ổn định | Ghi PlayerId của phiên và giữ tham chiếu đúng trong driver |
| Cộng lại tổng từ những người đang còn kết nối | Bỏ mất đóng góp người đã rời, trái hợp đồng | Giữ tổng đã nhận của lượt; thêm lịch sử nếu cần đối chiếu |
| Nhận trạm cho C vừa vào | Không phân biệt danh sách hiện hành và tập chốt đầu lượt | Kiểm tra Learner.RoundId bằng RoundId chung |
| Đòi hai Actor tới client trong cùng frame | Nhầm thứ tự câu lệnh server với trạng thái client | So RoundId trước khi ghép; thể hiện trạng thái chờ |
| Dùng BlueprintAuthorityOnly như một RPC | Metadata không tự chuyển execution sang server | Tạo luồng tương tác mạng đúng chủ thể ở bài riêng |
| Retry yêu cầu cũ sau Begin lượt mới | Thiếu ràng buộc thế hệ | Truyền và kiểm tra ExpectedRoundId, không sửa ngầm sang lượt hiện tại |
| Chỉ kiểm thử một cửa sổ | Chưa quan sát ranh giới server/remote | Có ca ít nhất một remote, ghi NetMode thực |

Getter không giải quyết ai được ghi hoặc dữ liệu thuộc vòng đời nào.

## 11. Bài thực hành độc lập

Mỗi bài dưới đây có dữ kiện riêng, không tiếp tục số liệu baseline. Chưa xem lời giải trước khi tự phân loại và tính kết quả.

### Bài 1. Chia trách nhiệm của trò ghép tranh hợp tác

Một phòng có luật cần ba người để bắt đầu. Cả nhóm phải ghép được sáu mảnh. Mỗi người có số lượt ghép hợp lệ công khai và màu viền giao diện do họ tự chọn cục bộ.

Phân công: điều kiện bắt đầu, tổng mảnh đã ghép, số lượt hợp lệ của từng người, màu viền UI và việc xác nhận một mảnh có được tính không. Giải thích một trường hợp dữ liệu không nên đưa vào PlayerState công khai.

### Bài 2. Tính mask và tổng mà không nhận trùng

Ca riêng có A/B, lượt 7 Active, tổng ban đầu 0, hai mask bằng 0. Thực hiện:

1. A xác nhận CERAMIC.
2. A xác nhận TEXTILE.
3. A xác nhận CERAMIC lần nữa.
4. B xác nhận GLASS.
5. B xác nhận TEXTILE.
6. A xác nhận GLASS.

Dùng đúng mục tiêu 4 và cổng phase của mẫu. Ghi bool/mã lỗi ở bước từ chối, tổng, phase và hai mask cuối. Không coi mask là số lượng.

### Bài 3. Bản hiển thị lệch lượt

Client có GameState lượt 12 Active tổng 0; hàng của A đang có PlayerState lượt 11 mask 7; hàng của B lượt 12 mask 0.

Thiết kế hai dòng UI cho A/B và nêu điều không được kết luận. Nếu 0,2 giây sau A vẫn chưa khớp, có nên tự sửa snapshot của A sang lượt 12 không? Vì sao?

### Bài 4. Người rời đi và tổng lịch sử

Lượt 4 đang Active. A đã đóng góp ba trạm, B chưa đóng góp, tổng 3. B rời phòng.

Theo hợp đồng mẫu, lượt có tự kết thúc không? A xác nhận lại GLASS được không? Hãy đề xuất một thay đổi sản phẩm để tránh chờ mãi, đồng thời chỉ rõ ít nhất hai nơi ngoài code luật phải cập nhật theo.

### Bài 5. Đánh giá báo cáo thử

Một báo cáo ghi:

“Chạy host một cửa sổ. Begin trả true và ForceNetUpdate đã gọi. Suy ra tất cả client nhận đủ từng tổng 1,2,3,4; vào muộn sẽ đúng và dữ liệu còn sau đổi map.”

Tách điều có thể có bằng chứng từ báo cáo khỏi những kết luận chưa được chứng minh. Viết lại một kết luận trung thực không tự tạo thêm kết quả thực nghiệm.

## 12. Câu hỏi tự kiểm tra

1. Vì sao instance GameMode không phải nguồn đọc tiến độ phù hợp trên remote client?
2. Trong fixture, lớp nào quyết định nhận một trạm, lớp nào lưu tổng đã nhận và lớp nào giữ mask theo người?
3. Vì sao PlayerState không phải nơi mặc định để cất token đăng nhập?
4. `BlueprintAuthorityOnly` có tự gửi lời gọi từ widget client đến server không?
5. Vì sao cả snapshot chung và snapshot người đều có RoundId?
6. Tổng lượt có nhất thiết bằng tổng mask của các PlayerState đang còn trong PlayerArray không?
7. Khi TryFinishRound trả true ở tổng 1/4, có thể dịch Phase thành “đã đạt mục tiêu” không?
8. Việc TryBeginRound reset mask có chứng minh mask được giữ đúng qua seamless travel không?
9. Nếu server trả true nhưng UI remote chưa đổi trong cùng frame, đã đủ dữ kiện kết luận luật sai chưa?
10. Tại sao driver baseline giữ tham chiếu A/B trong một phiên thay vì luôn lấy index 0/1 từ danh sách?

## 13. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án Bài 1–5</summary>

**Bài 1**

- Luật ba người và việc một mảnh có hợp lệ: GameMode quyết định trên server.
- Tổng sáu mảnh: GameState công bố cho cả phòng.
- Số lượt hợp lệ của từng người: PlayerState, nếu đó là dữ liệu công khai theo hợp đồng.
- Màu viền chỉ ảnh hưởng widget hiện tại: trình bày cục bộ, không cần đưa vào ba lớp chỉ để mọi dữ liệu ở chung.
- Token đăng nhập hoặc đáp án bí mật không đặt vào PlayerState công khai. “Theo người” mô tả dữ liệu thuộc ai, không chứng minh chỉ ai được đọc.

Điểm quan trọng là luật và dữ liệu quyết định được cập nhật ở server; widget không tự quyết định một mảnh có được cộng chỉ vì nhìn thấy thao tác kéo thả.

**Bài 2**

- Bước 1: true, A mask 4, B mask 0, tổng 1 Active.
- Bước 2: true, A mask 6, B mask 0, tổng 2 Active.
- Bước 3: false DUPLICATE_STATION, không đổi.
- Bước 4: true, A mask 6, B mask 1, tổng 3 Active.
- Bước 5: true, A mask 6, B mask 3, tổng 4 Finished.
- Bước 6: false NOT_ACTIVE, không bật thêm bit GLASS cho A.

Kết quả cuối A có hai trạm, B có hai trạm, dù mask lần lượt là 6 và 3. Giai đoạn đóng ngăn xác nhận mới trước khi kiểm tra liệu trạm đó còn mới với A hay không.

**Bài 3**

Hàng A: “đang đồng bộ tiến độ lượt 12”, không hiển thị ba trạm cũ như đóng góp mới. Hàng B: “0 trạm của lượt 12”. Tổng chung vẫn đọc theo GameState 0.

Không kết luận A vừa mất dữ liệu hoặc server nhận sai chỉ từ snapshot lệch thế hệ. Không tự ghi lại RoundId của A trên client: điều đó tạo một tổ hợp chưa từng được server chấp nhận và che nguyên nhân chưa sẵn sàng. Thời gian chờ có thể dùng cho thông báo/debug, không thay quyền quyết định dữ liệu.

**Bài 4**

Lượt không tự kết thúc theo code mẫu. A đã có GLASS nên yêu cầu lặp bị DUPLICATE_STATION khi lượt vẫn Active. Có thể chọn chính sách “khi không còn khả năng đạt mục tiêu, kết thúc với lý do không đủ thành viên” hoặc “điều phối viên dừng sớm”.

Nếu tự hủy, phải cập nhật hợp đồng sản phẩm, lý do kết thúc/hiển thị UI, ma trận test rời đi và có thể dữ liệu công bố. Không chỉ thêm một if trong Logout rồi để UI vẫn coi mọi Finished là thành công.

**Bài 5**

Báo cáo chỉ cho biết người viết nói đã quan sát Begin true ở host và code gọi ForceNetUpdate; nếu không kèm log/cấu hình, mức bằng chứng còn thấp hơn một phiếu thử hoàn chỉnh. Không có remote nên chưa chứng minh replication ở remote, thứ tự nhận mọi tổng trung gian, late join hoặc travel.

Có thể viết: “Trong phiên host một cửa sổ được mô tả, Begin trả true. Chưa có bằng chứng cho remote client, vào muộn hoặc chuyển map; cần ca thử riêng trước khi nhận các hành vi đó đạt.” Không ghi những cổng chưa chạy thành PASS.

</details>

<details>
<summary>Đáp án Câu hỏi 1–10</summary>

1. GameMode không có instance sống trên remote client của game mạng. Client đọc trạng thái được công bố qua GameState thay vì cố truy cập trọng tài server.
2. GameMode xét luật; GameState giữ tổng và phase của lượt; PlayerState giữ RoundId/mask của người. Đặt biến đúng lớp vẫn phải đi cùng đúng đường ghi.
3. PlayerState thông thường replicate tới các client và không phải kho bí mật mặc định. Token cần thiết kế truy cập khác, không đưa vào fixture công khai.
4. Không. Metadata không tạo đường RPC, không thay việc chọn chủ thể mạng và kiểm tra server. Fixture chỉ có API server-local.
5. Để từ chối yêu cầu cũ và tránh ghép dữ liệu của hai lượt khi client chưa nhận đủ. Nó không tạo transaction xuyên Actor.
6. Không. Đóng góp người rời phòng vẫn ở tổng, trong khi hàng PlayerState của họ có thể không còn trong danh sách hiện hành. Cần lịch sử riêng nếu muốn dựng lại toàn bộ.
7. Không. Finished còn bao gồm dừng sớm; tổng 1 nhỏ hơn mục tiêu 4. UI cần phân biệt kết thúc và đạt mục tiêu.
8. Không. Reset trong cùng World không kiểm chứng các đường lifecycle khác. Fixture không triển khai travel/reconnect persistence.
9. Chưa. Cần tách snapshot server, dữ liệu client đã nhận và logic widget. Chậm hiển thị chưa chỉ ra cổng luật nào sai.
10. Thứ tự danh sách không phải định danh ổn định. Giữ tham chiếu đã gắn nhãn trong ca và ghi PlayerId giúp không đổi người giữa các bước.

</details>

## 14. Checklist nghiệm thu và mở rộng ca

- [ ] Chỉ ra được ba trách nhiệm quyết định, công bố chung và dữ liệu theo người trong code.
- [ ] Xác nhận map đang dùng đúng ba lớp runtime, không chỉ nhìn tên asset Blueprint.
- [ ] Mô tả được caller server-local của API, không gọi nó là RPC.
- [ ] Ghi snapshot server sau từng bước S0–S9 và đối chiếu cả trường hợp không đổi.
- [ ] Kiểm tra yêu cầu lặp không tăng tổng và yêu cầu cũ không bật bit của lượt mới.
- [ ] Đọc mask như tập bit, không dùng giá trị số trực tiếp làm số trạm.
- [ ] Thử ít nhất một remote client trước khi kết luận về hiển thị mạng.
- [ ] So RoundId trước khi ghép dòng cá nhân với lượt chung trên UI.
- [ ] Không coi PlayerState là kho bí mật hoặc nơi lưu bền tự động.
- [ ] Thu riêng bằng chứng người vào muộn và người rời đi đúng setup.
- [ ] Giữ tổng đã nhận khi người rời nếu vẫn dùng hợp đồng của mẫu.
- [ ] Phân biệt Finished do đủ mục tiêu với dừng sớm trước khi thiết kế phần thưởng.
- [ ] Giữ CHƯA CHẠY cho cấu hình build/runtime chưa có bằng chứng.
- [ ] Dọn timer driver, tham chiếu A/B và log của phiên thử trước khi bắt đầu phiên mới.

**Kết luận:** GameMode áp dụng luật, GameState công bố trạng thái lượt và PlayerState giữ tiến độ theo người. Client đọc bản công bố, không tự trở thành trọng tài.

## 15. Tài liệu tham khảo

Nguồn chính thức Epic; các hướng dẫn có ghim phiên bản được ghi ngay trong tên. Quick Reference, Execution Order và PostLogin không ghim phiên bản hiện hiển thị UE 5.9 khi đối chiếu; dùng chúng để tra hợp đồng, không coi là chứng nhận fixture đã build trên 5.9. Các API ghim 5.5 cần đối chiếu header của engine project thực khi tích hợp.

1. [Game Mode and Game State — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/game-mode-and-game-state-in-unreal-engine?application_version=5.6): vai trò của mode/state, lifecycle và cặp lớp Base so với cặp lớp có match state.
2. [Gameplay Framework Quick Reference](https://dev.epicgames.com/documentation/unreal-engine/gameplay-framework-quick-reference-in-unreal-engine?lang=en-US): đối chiếu vai trò của GameState, PlayerState, Controller và Pawn; trang hiện hành khi tra cứu.
3. [AGameModeBase — UE 5.5 API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/AGameModeBase?application_version=5.5): GameStateClass, PlayerStateClass, helper GetGameState và các điểm lifecycle. Đối chiếu header của engine thực khi tích hợp UE 5.6.
4. [APlayerState — UE 5.5 API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/GameFramework/APlayerState?application_version=5.5): phạm vi dữ liệu PlayerState và tính chất công khai qua replication thông thường.
5. [Replicate Actor Properties — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicate-actor-properties-in-unreal-engine?application_version=5.6): khai báo property và đăng ký replication ở C++.
6. [Replicated Object Execution Order](https://dev.epicgames.com/documentation/en-us/unreal-engine/replicated-object-execution-order-in-unreal-engine): giới hạn giả định thứ tự nhận/callback; không xem thứ tự câu lệnh server là transaction UI.
7. [Testing Multiplayer — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/testing-multiplayer-in-unreal-engine?application_version=5.6): bố trí cửa sổ, số người và lựa chọn listen/dedicated khi tạo bằng chứng thực.
8. [AGameModeBase::PostLogin](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AGameModeBase/PostLogin): mốc sau login thành công; trang API hiện hành, không phải chứng nhận fixture đã chạy.

