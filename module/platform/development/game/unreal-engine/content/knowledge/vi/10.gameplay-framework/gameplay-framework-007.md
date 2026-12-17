# Chọn Subsystem theo phạm vi engine, game instance, world hoặc local player

> **Trọng tâm bài học:** Một dịch vụ truy cập được từ nhiều nơi chưa chắc cần sống trên toàn engine. **Nguyên tắc cốt lõi:** Chọn phạm vi theo chủ thể sở hữu dữ liệu, ranh giới khởi tạo và thời điểm phải bỏ dữ liệu; sau đó lấy đúng instance từ ngữ cảnh của người gọi.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại một yêu cầu vào `UEngineSubsystem`, `UGameInstanceSubsystem`, `UWorldSubsystem` hoặc `ULocalPlayerSubsystem` bằng tiêu chí vòng đời cụ thể.
2. Lấy subsystem qua engine, game instance, world hoặc local player đúng ngữ cảnh, xử lý trường hợp không có instance.
3. Phân biệt nhiều world/PIE instance với nhiều local player trong cùng một game instance.
4. Lọc world được hỗ trợ mà không giả định mọi world đều là một phiên gameplay.
5. Thiết kế dữ liệu qua chuyển map mà không giữ nhầm Actor, widget hoặc World của map cũ.
6. Lập ma trận thử để chứng minh dữ liệu chung đúng nơi, riêng đúng người và được bỏ đúng ranh giới.

## 1. Bối cảnh và phạm vi

Bài thuộc chương **Gameplay Framework**, trong module Unreal Engine với Blueprint và C++. Ví dụ là phòng triển lãm ảo, không có mạng, tài khoản trực tuyến, ghi đĩa hoặc tác vụ nền. Chúng được nêu như ranh giới thiết kế, không được xem là chức năng đã triển khai.

**Mốc đọc tài liệu:** hướng dẫn Subsystems được ghim UE 5.6; các API lớp nền và local player bên dưới được đối chiếu ở nhánh tài liệu UE 5.5. Mã là fixture để người học tích hợp trong project C++ và kiểm chứng với header của engine thực tế. **Chưa có lượt UHT/build, PIE, standalone hay packaged được thực hiện cho fixture này.** Mọi bảng hành vi là kỳ vọng, không phải log đã đo.

## 2. Chọn chủ thể trước khi chọn accessor

### 2.1. Một yêu cầu, bốn cách hiểu rất khác nhau

Nhóm làm triển lãm có bốn nhu cầu:

- Công cụ chẩn đoán cần đếm số lần người học chủ động bấm nút probe trong engine đang chạy.
- Một lượt tham quan cần nhớ các khu đã xem khi đi từ map Garden sang Archive.
- Mỗi world cần ghi riêng các khu đã xem trong chính world đó.
- Mỗi người chơi trên máy cần chọn bảng chú thích ngắn hoặc chi tiết.

Nếu dồn cả bốn vào một biến static, bản demo một cửa sổ có thể trông đúng. Nhưng khi mở lại PIE, thêm người chơi chia màn hình hoặc tạo world khác, ý nghĩa dữ liệu sẽ lẫn nhau. Lỗi nằm ở phạm vi sở hữu chứ không nhất thiết nằm ở thuật toán tăng số.

Bảng sau là **quyết định cho sản phẩm mẫu**, không phải quy tắc rằng mọi thống kê, mọi cấu hình và mọi cache đều phải đặt cùng một chỗ:

| Dữ liệu của mẫu | Chủ thể được chọn | Vì sao phạm vi này phù hợp | Ranh giới cần nhận biết |
| --- | --- | --- | --- |
| Số lần probe chẩn đoán | Engine subsystem | Cố ý cộng từ các phiên cùng dùng engine instance đó | Không reset chỉ vì dừng một lượt PIE |
| Tập khu đã xem trong lượt tham quan | GameInstance subsystem | Một lượt ứng dụng có thể đi qua nhiều world | Không sống qua việc game instance bị thay thế hoặc tắt |
| Tập khu đã xem trong world hiện hành | World subsystem | Hai world không được cộng chung | Streaming thêm một sublevel không mặc nhiên tạo world mới |
| Chế độ chi tiết của một người trên máy | LocalPlayer subsystem | Hai local player trong cùng game instance có thể chọn khác nhau | Không đồng nhất local player với một remote player trên server |

Epic mô tả subsystem là lớp được tự tạo instance và quản lý vòng đời gắn với một chủ thể engine, thay vì buộc ta nhét thêm mọi dịch vụ vào lớp engine/game instance tự viết. Accessor vẫn cần đúng chủ thể; cơ chế này không tự biết nghiệp vụ nào nên dùng chung. [Programming Subsystems — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-subsystems-in-unreal-engine?application_version=5.6)

### 2.2. Câu hỏi quyết định và quyền sửa

Với từng field, hỏi: hai PIE instance có được chung state không; qua World mới dữ liệu còn không; hai local player có được sửa nhau không; chủ thể kết thúc thì nguồn công việc nào phải ngừng; ai có quyền ghi?

Đừng bắt đầu bằng getter ngắn nhất. Subsystem không thay GameMode/server authority, không tự SaveGame và không biến tùy chọn máy này thành thiết lập tài khoản trên mọi máy. Bài chỉ kiểm tra vòng đời cục bộ; những khả năng ấy cần thiết kế riêng.

## 3. Đọc vòng đời theo chủ thể

### 3.1. Engine và module

`UEngineSubsystem` là dynamic subsystem. Module chứa lớp và collection engine tham gia thời điểm tạo/khởi tạo, nên không hứa một dịch vụ cụ thể có mặt từ đầu tới cuối tiến trình bất kể module đã load/unload. [UEngineSubsystem API — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/UEngineSubsystem?application_version=5.5)

Fixture dùng module game load thông thường. Hai lượt PIE dùng cùng engine instance có thể giữ chung bộ đếm chẩn đoán, nhưng hai tiến trình game không tự chia sẻ nó. Phải ghi điều kiện khởi chạy trước khi so sánh.

### 3.2. GameInstance không phải World

`UGameInstanceSubsystem` theo game instance chứa nó. API GameInstance phân biệt standalone với PIE, trong đó mỗi PIE instance có GameInstance riêng. [UGameInstance API — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UGameInstance?application_version=5.5)

Vì thế, tập khu đã xem có thể qua Garden → Archive nếu giữ cùng GameInstance. Nhưng Actor Garden không tự hợp lệ cho Archive; lưu mã khu dạng giá trị thay vì giữ Actor cũ. Reset lượt tham quan là chính sách nghiệp vụ, không nhất thiết chờ Deinitialize. Mẫu không có nút reset: ca cần session rỗng phải dùng GameInstance mới.

### 3.3. World có loại và danh tính

`UWorldSubsystem` có `DoesSupportWorldType` để lớp con giới hạn loại world; `OnWorldBeginPlay`/`PostInitialize` là các mốc riêng, không phải constructor. [UWorldSubsystem API — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/UWorldSubsystem?application_version=5.5)

Mẫu whitelist Game và PIE; đây là quyết định của mẫu, không phải khẳng định mọi mặc định của lớp nền. Preview/editor world không được dùng như gameplay world. Thêm sublevel trong cùng World không mặc nhiên reset World subsystem; muốn state riêng từng khu stream cần thêm key hoặc chủ thể phù hợp.

### 3.4. LocalPlayer không phải Controller bất biến

Local player có thể tồn tại qua map; splitscreen có nhiều người cục bộ, dedicated server không có local player. [ULocalPlayer API — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/ULocalPlayer?application_version=5.5)

Do đó, tùy chọn UI cần theo đúng local player, không theo Pawn hiện tại hay remote controller trên server. Controller là đường tìm chủ thể tại thời điểm gọi; xóa rồi tạo lại local player có thể tạo scope mới.

API `ULocalPlayerSubsystem` có `PlayerControllerChanged`. Mẫu không override vì không giữ controller/widget/binding. Nếu thêm chúng, phải xem lại lifecycle thay vì chỉ cache thêm pointer. [ULocalPlayerSubsystem API — UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/ULocalPlayerSubsystem?application_version=5.5)

## 4. Hợp đồng của phòng thí nghiệm GalleryScopes

### 4.1. Dữ kiện cố định

Dùng project C++ minh họa tên `GalleryScopes`:

- Hai map `L_GardenScopes` và `L_ArchiveScopes`.
- Mỗi map có đúng một Actor `AGalleryScopeProbe`.
- Hai mã khu hợp lệ: `GLASS` và `CERAMIC`.
- Mỗi subsystem tạo một GUID mới khi `Initialize`.
- Engine lưu số lần gọi probe thành công.
- Session và world lưu **tập** mã khu, nên ghi trùng thành công nhưng không tăng số phần tử.
- Local player lưu bool `bDetailed`, mặc định false.
- Mọi API của fixture được gọi đồng bộ trên game thread.

GUID chỉ dùng đối chiếu instance trong ca thử. Nó không là ID tài khoản, key lưu bền, token bảo mật hoặc cam kết tồn tại sau restart.

### 4.2. Bất biến

1. Subsystem không giữ Actor, PlayerController, World khác scope hoặc widget.
2. Chỉ chủ thể tương ứng cấp ra subsystem; không `NewObject` một bản dự phòng.
3. Các thao tác độc lập: tăng probe không đánh dấu khu, đánh dấu session không tự đánh dấu world.
4. ID khu ngoài whitelist bị từ chối trước khi sửa tập.
5. Getter mô tả không tăng bộ đếm.
6. Destroy Actor probe không reset subsystem của các chủ thể còn sống.
7. Sau EndPlay, endpoint của chính probe ấy từ chối phục vụ.
8. Không có replication, SaveGame, timer, delegate hay async task trong mã này.

Điểm 3 quan trọng: fixture **không** giả làm một giao dịch commit qua bốn dịch vụ. Ta chủ động gọi từng phép thay đổi để nhìn thấy ranh giới dữ liệu.

### 4.3. Luồng resolve

```mermaid
flowchart TD
    A["Caller gọi probe"] --> B{"Game thread và probe đang hoạt động?"}
    B -->|Không| X["Từ chối, không sửa"]
    B -->|Có| C["Lấy World từ probe hiện tại"]
    C --> D{"World Game hoặc PIE?"}
    D -->|Không| X
    D -->|Có| E["Lấy GameInstance của đúng World"]
    E --> F["Lấy Engine, Session và World subsystem"]
    F --> G{"Đủ instance và ready?"}
    G -->|Không| X
    G -->|Có| H{"Lệnh có theo local player?"}
    H -->|Không| I["Thực hiện một phép đúng scope"]
    H -->|Có| J["Kiểm tra Controller cùng World và là local"]
    J --> K["Lấy LocalPlayer và kiểm tra cùng GameInstance"]
    K --> L{"Có LocalPlayer subsystem ready?"}
    L -->|Không| X
    L -->|Có| M["Đọc hoặc sửa tùy chọn của đúng local player"]
```

Đường resolve chỉ tồn tại trong một lời gọi đồng bộ. Không giữ các raw pointer lấy được để dùng ở frame sau, sau travel hoặc trong callback.

## 5. Sản phẩm mẫu: bốn scope trong phòng triển lãm

### 5.1. Chuẩn bị tích hợp

Đặt bốn tệp dưới source của module game hiện có:

```text
Source/GalleryScopes/
  GalleryScopes.Build.cs       (tệp module sẵn có)
  GalleryScopeSubsystems.h
  GalleryScopeSubsystems.cpp
  GalleryScopeProbe.h
  GalleryScopeProbe.cpp
```

Dùng dependency `Core`, `CoreUObject` và `Engine` trong Build.cs. Không tạo lại module chính hoặc thêm `IMPLEMENT_PRIMARY_GAME_MODULE` thứ hai. Macro export trong mẫu là `GALLERYSCOPES_API`; nếu module thật có tên khác, thay macro đúng tên. Giữ generated include ở cuối danh sách include của mỗi header có UCLASS.

Các field native chỉ chứa bool, int, GUID và tập FName. Không có UObject cần truy vết trong chúng; việc không gắn UPROPERTY ở đây là lựa chọn có chủ đích. Nó cũng nghĩa là mẫu chưa cung cấp reflection/edit defaults, replication hoặc serialization cho các field ấy.

### 5.2. GalleryScopeSubsystems.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/World.h"
#include "Subsystems/EngineSubsystem.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Subsystems/WorldSubsystem.h"
#include "Subsystems/LocalPlayerSubsystem.h"
#include "GalleryScopeSubsystems.generated.h"

UCLASS()
class GALLERYSCOPES_API UGalleryEngineProbeSubsystem final
    : public UEngineSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool IsReady() const { return bReady; }
    FGuid GetScopeId() const { return ScopeId; }
    int32 GetProbeCount() const { return ProbeCount; }
    bool TryRecordProbe();

private:
    FGuid ScopeId;
    int32 ProbeCount = 0;
    bool bReady = false;
};

UCLASS()
class GALLERYSCOPES_API UGalleryVisitSessionSubsystem final
    : public UGameInstanceSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool IsReady() const { return bReady; }
    FGuid GetScopeId() const { return ScopeId; }
    int32 GetSectionCount() const { return Sections.Num(); }
    FString DescribeSections() const;
    bool TryRememberSection(FName SectionId);

private:
    FGuid ScopeId;
    TSet<FName> Sections;
    bool bReady = false;
};

UCLASS()
class GALLERYSCOPES_API UGalleryWorldSectionsSubsystem final
    : public UWorldSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool IsReady() const { return bReady; }
    FGuid GetScopeId() const { return ScopeId; }
    int32 GetSectionCount() const { return Sections.Num(); }
    FString DescribeSections() const;
    bool TryRememberSection(FName SectionId);

protected:
    virtual bool DoesSupportWorldType(
        const EWorldType::Type WorldType) const override;

private:
    FGuid ScopeId;
    TSet<FName> Sections;
    bool bReady = false;
};

UCLASS()
class GALLERYSCOPES_API UGalleryPlayerViewSubsystem final
    : public ULocalPlayerSubsystem
{
    GENERATED_BODY()

public:
    virtual void Initialize(FSubsystemCollectionBase& Collection) override;
    virtual void Deinitialize() override;

    bool IsReady() const { return bReady; }
    FGuid GetScopeId() const { return ScopeId; }
    bool IsDetailed() const { return bDetailed; }
    bool TrySetDetailed(bool bNewDetailed);

private:
    FGuid ScopeId;
    bool bDetailed = false;
    bool bReady = false;
};
```

### 5.3. GalleryScopeSubsystems.cpp

```cpp
#include "GalleryScopeSubsystems.h"

namespace
{
    bool IsKnownGallerySection(const FName SectionId)
    {
        return SectionId == FName(TEXT("GLASS"))
            || SectionId == FName(TEXT("CERAMIC"));
    }

    FString FormatGallerySections(const TSet<FName>& Sections)
    {
        TArray<FString> Names;
        Names.Reserve(Sections.Num());

        for (const FName SectionId : Sections)
        {
            Names.Add(SectionId.ToString());
        }

        Names.Sort();

        return Names.IsEmpty()
            ? FString(TEXT("-"))
            : FString::Join(Names, TEXT(","));
    }

    void LogScopeLifecycle(
        const TCHAR* Phase,
        const TCHAR* Scope,
        const FGuid& Id,
        const UObject* Owner)
    {
        UE_LOG(
            LogTemp,
            Log,
            TEXT("[GalleryScopes] %s scope=%s id=%s owner=%s"),
            Phase,
            Scope,
            *Id.ToString(),
            *GetPathNameSafe(Owner));
    }
}

void UGalleryEngineProbeSubsystem::Initialize(
    FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    ProbeCount = 0;
    ScopeId = FGuid::NewGuid();
    bReady = true;
    LogScopeLifecycle(TEXT("Init"), TEXT("Engine"), ScopeId, GetOuter());
}

void UGalleryEngineProbeSubsystem::Deinitialize()
{
    bReady = false;
    LogScopeLifecycle(TEXT("Deinit"), TEXT("Engine"), ScopeId, GetOuter());
    ProbeCount = 0;
    ScopeId.Invalidate();
    Super::Deinitialize();
}

bool UGalleryEngineProbeSubsystem::TryRecordProbe()
{
    if (!IsInGameThread() || !bReady || ProbeCount == MAX_int32)
    {
        return false;
    }

    ++ProbeCount;
    return true;
}

void UGalleryVisitSessionSubsystem::Initialize(
    FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Sections.Reset();
    ScopeId = FGuid::NewGuid();
    bReady = true;
    LogScopeLifecycle(TEXT("Init"), TEXT("Session"), ScopeId, GetOuter());
}

void UGalleryVisitSessionSubsystem::Deinitialize()
{
    bReady = false;
    LogScopeLifecycle(TEXT("Deinit"), TEXT("Session"), ScopeId, GetOuter());
    Sections.Reset();
    ScopeId.Invalidate();
    Super::Deinitialize();
}

FString UGalleryVisitSessionSubsystem::DescribeSections() const
{
    return FormatGallerySections(Sections);
}

bool UGalleryVisitSessionSubsystem::TryRememberSection(
    const FName SectionId)
{
    if (!IsInGameThread() || !bReady || !IsKnownGallerySection(SectionId))
    {
        return false;
    }

    Sections.Add(SectionId);
    return true;
}

bool UGalleryWorldSectionsSubsystem::DoesSupportWorldType(
    const EWorldType::Type WorldType) const
{
    return WorldType == EWorldType::Game
        || WorldType == EWorldType::PIE;
}

void UGalleryWorldSectionsSubsystem::Initialize(
    FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    Sections.Reset();
    ScopeId = FGuid::NewGuid();
    bReady = true;
    LogScopeLifecycle(TEXT("Init"), TEXT("World"), ScopeId, GetOuter());
}

void UGalleryWorldSectionsSubsystem::Deinitialize()
{
    bReady = false;
    LogScopeLifecycle(TEXT("Deinit"), TEXT("World"), ScopeId, GetOuter());
    Sections.Reset();
    ScopeId.Invalidate();
    Super::Deinitialize();
}

FString UGalleryWorldSectionsSubsystem::DescribeSections() const
{
    return FormatGallerySections(Sections);
}

bool UGalleryWorldSectionsSubsystem::TryRememberSection(
    const FName SectionId)
{
    if (!IsInGameThread() || !bReady || !IsKnownGallerySection(SectionId))
    {
        return false;
    }

    Sections.Add(SectionId);
    return true;
}

void UGalleryPlayerViewSubsystem::Initialize(
    FSubsystemCollectionBase& Collection)
{
    Super::Initialize(Collection);
    bDetailed = false;
    ScopeId = FGuid::NewGuid();
    bReady = true;
    LogScopeLifecycle(TEXT("Init"), TEXT("LocalPlayer"), ScopeId, GetOuter());
}

void UGalleryPlayerViewSubsystem::Deinitialize()
{
    bReady = false;
    LogScopeLifecycle(TEXT("Deinit"), TEXT("LocalPlayer"), ScopeId, GetOuter());
    bDetailed = false;
    ScopeId.Invalidate();
    Super::Deinitialize();
}

bool UGalleryPlayerViewSubsystem::TrySetDetailed(
    const bool bNewDetailed)
{
    if (!IsInGameThread() || !bReady)
    {
        return false;
    }

    bDetailed = bNewDetailed;
    return true;
}
```

### 5.4. Giới hạn của hiện thực

Initialize chỉ tạo state của subsystem, không tìm Pawn/widget hoặc gọi dịch vụ khác scope. Deinitialize ngừng phục vụ rồi dọn các giá trị tự sở hữu. Mẫu không có timer/delegate/task; nếu thêm, phải gỡ đúng nguồn, không mong Super tự dọn đăng ký của bạn.

Mọi getter cũng thuộc hợp đồng game thread. Guard trong hàm sửa không làm toàn lớp thread-safe. Hai tập Section có thuật toán giống nhau nhưng state riêng; tái sử dụng logic không đồng nghĩa chia sẻ dữ liệu.

## 6. Endpoint kiểm tra: luôn resolve lại từ ngữ cảnh hiện tại

### 6.1. GalleryScopeProbe.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryScopeProbe.generated.h"

class APlayerController;
class UGalleryPlayerViewSubsystem;
struct FGalleryResolvedCore;

UCLASS()
class GALLERYSCOPES_API AGalleryScopeProbe final : public AActor
{
    GENERATED_BODY()

public:
    AGalleryScopeProbe();

    UFUNCTION(BlueprintCallable, Category = "Gallery|Scopes")
    bool RecordEngineProbe(FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Scopes")
    bool RememberForSession(FName SectionId, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Scopes")
    bool RememberForWorld(FName SectionId, FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery|Scopes")
    bool SetDetailedFor(
        APlayerController* ForPlayer,
        bool bNewDetailed,
        FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery|Scopes")
    FString DescribeCore() const;

    UFUNCTION(BlueprintPure, Category = "Gallery|Scopes")
    FString DescribeForPlayer(APlayerController* ForPlayer) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    bool ResolveCore(
        FGalleryResolvedCore& OutCore,
        FString& OutError) const;

    bool ResolveLocal(
        APlayerController* ForPlayer,
        UGalleryPlayerViewSubsystem*& OutView,
        FString& OutError) const;

    bool bAcceptingCommands = false;
};
```

### 6.2. GalleryScopeProbe.cpp

```cpp
#include "GalleryScopeProbe.h"

#include "GalleryScopeSubsystems.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"

struct FGalleryResolvedCore
{
    UWorld* World = nullptr;
    UGalleryEngineProbeSubsystem* EngineProbe = nullptr;
    UGalleryVisitSessionSubsystem* Session = nullptr;
    UGalleryWorldSectionsSubsystem* WorldSections = nullptr;
};

AGalleryScopeProbe::AGalleryScopeProbe()
{
    PrimaryActorTick.bCanEverTick = false;
    bReplicates = false;
}

void AGalleryScopeProbe::BeginPlay()
{
    Super::BeginPlay();
    bAcceptingCommands = true;
}

void AGalleryScopeProbe::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bAcceptingCommands = false;
    Super::EndPlay(EndPlayReason);
}

bool AGalleryScopeProbe::ResolveCore(
    FGalleryResolvedCore& OutCore,
    FString& OutError) const
{
    OutCore = {};
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("WRONG_THREAD");
        return false;
    }

    if (!bAcceptingCommands)
    {
        OutError = TEXT("PROBE_NOT_ACTIVE");
        return false;
    }

    UWorld* World = GetWorld();

    if (!IsValid(World)
        || (World->WorldType != EWorldType::Game
            && World->WorldType != EWorldType::PIE))
    {
        OutError = TEXT("UNSUPPORTED_WORLD");
        return false;
    }

    UGameInstance* GameInstance = World->GetGameInstance();

    if (!IsValid(GameInstance))
    {
        OutError = TEXT("NO_GAME_INSTANCE");
        return false;
    }

    UEngine* Engine = GameInstance->GetEngine();

    if (!IsValid(Engine))
    {
        OutError = TEXT("NO_ENGINE");
        return false;
    }

    UGalleryEngineProbeSubsystem* EngineProbe =
        Engine->GetEngineSubsystem<UGalleryEngineProbeSubsystem>();

    UGalleryVisitSessionSubsystem* Session =
        GameInstance->GetSubsystem<UGalleryVisitSessionSubsystem>();

    UGalleryWorldSectionsSubsystem* WorldSections =
        World->GetSubsystem<UGalleryWorldSectionsSubsystem>();

    if (!IsValid(EngineProbe)
        || !IsValid(Session)
        || !IsValid(WorldSections))
    {
        OutError = TEXT("MISSING_CORE_SUBSYSTEM");
        return false;
    }

    if (!EngineProbe->IsReady()
        || !Session->IsReady()
        || !WorldSections->IsReady())
    {
        OutError = TEXT("CORE_NOT_READY");
        return false;
    }

    OutCore.World = World;
    OutCore.EngineProbe = EngineProbe;
    OutCore.Session = Session;
    OutCore.WorldSections = WorldSections;
    return true;
}

bool AGalleryScopeProbe::ResolveLocal(
    APlayerController* ForPlayer,
    UGalleryPlayerViewSubsystem*& OutView,
    FString& OutError) const
{
    OutView = nullptr;

    FGalleryResolvedCore Core;
    if (!ResolveCore(Core, OutError))
    {
        return false;
    }

    if (!IsValid(ForPlayer)
        || ForPlayer->GetWorld() != Core.World
        || !ForPlayer->IsLocalController())
    {
        OutError = TEXT("NOT_A_LOCAL_CONTROLLER_IN_THIS_WORLD");
        return false;
    }

    ULocalPlayer* LocalPlayer = ForPlayer->GetLocalPlayer();

    if (!IsValid(LocalPlayer)
        || LocalPlayer->GetGameInstance()
            != Core.World->GetGameInstance())
    {
        OutError = TEXT("NO_MATCHING_LOCAL_PLAYER");
        return false;
    }

    UGalleryPlayerViewSubsystem* View =
        LocalPlayer->GetSubsystem<UGalleryPlayerViewSubsystem>();

    if (!IsValid(View) || !View->IsReady())
    {
        OutError = TEXT("LOCAL_VIEW_NOT_READY");
        return false;
    }

    OutView = View;
    return true;
}

bool AGalleryScopeProbe::RecordEngineProbe(FString& OutError)
{
    FGalleryResolvedCore Core;
    if (!ResolveCore(Core, OutError))
    {
        return false;
    }

    if (!Core.EngineProbe->TryRecordProbe())
    {
        OutError = TEXT("ENGINE_PROBE_REJECTED");
        return false;
    }

    return true;
}

bool AGalleryScopeProbe::RememberForSession(
    const FName SectionId,
    FString& OutError)
{
    FGalleryResolvedCore Core;
    if (!ResolveCore(Core, OutError))
    {
        return false;
    }

    if (!Core.Session->TryRememberSection(SectionId))
    {
        OutError = TEXT("SESSION_SECTION_REJECTED");
        return false;
    }

    return true;
}

bool AGalleryScopeProbe::RememberForWorld(
    const FName SectionId,
    FString& OutError)
{
    FGalleryResolvedCore Core;
    if (!ResolveCore(Core, OutError))
    {
        return false;
    }

    if (!Core.WorldSections->TryRememberSection(SectionId))
    {
        OutError = TEXT("WORLD_SECTION_REJECTED");
        return false;
    }

    return true;
}

bool AGalleryScopeProbe::SetDetailedFor(
    APlayerController* ForPlayer,
    const bool bNewDetailed,
    FString& OutError)
{
    UGalleryPlayerViewSubsystem* View = nullptr;

    if (!ResolveLocal(ForPlayer, View, OutError))
    {
        return false;
    }

    if (!View->TrySetDetailed(bNewDetailed))
    {
        OutError = TEXT("LOCAL_VIEW_REJECTED");
        return false;
    }

    return true;
}

FString AGalleryScopeProbe::DescribeCore() const
{
    FGalleryResolvedCore Core;
    FString Error;

    if (!ResolveCore(Core, Error))
    {
        return FString(TEXT("Unavailable: ")) + Error;
    }

    return FString::Printf(
        TEXT("Engine=%s Probes=%d | Session=%s Sections=%s | ")
        TEXT("World=%s Sections=%s | Map=%s Type=%d NetMode=%d"),
        *Core.EngineProbe->GetScopeId().ToString(),
        Core.EngineProbe->GetProbeCount(),
        *Core.Session->GetScopeId().ToString(),
        *Core.Session->DescribeSections(),
        *Core.WorldSections->GetScopeId().ToString(),
        *Core.WorldSections->DescribeSections(),
        *Core.World->GetMapName(),
        static_cast<int32>(Core.World->WorldType),
        static_cast<int32>(Core.World->GetNetMode()));
}

FString AGalleryScopeProbe::DescribeForPlayer(
    APlayerController* ForPlayer) const
{
    UGalleryPlayerViewSubsystem* View = nullptr;
    FString Error;

    if (!ResolveLocal(ForPlayer, View, Error))
    {
        return FString(TEXT("Unavailable: ")) + Error;
    }

    return FString::Printf(
        TEXT("LocalPlayerScope=%s Detailed=%s Controller=%s"),
        *View->GetScopeId().ToString(),
        View->IsDetailed() ? TEXT("true") : TEXT("false"),
        *GetPathNameSafe(ForPlayer));
}
```

### 6.3. Kiểm tra quyền truy cập theo scope

Dạng Epic thường minh họa là `GEngine->GetEngineSubsystem<T>()`. Mẫu đi qua Engine của GameInstance rồi dùng cùng loại accessor để thể hiện ngữ cảnh đang đo. Engine subsystem vẫn không trở thành dữ liệu riêng của World.

| Dữ liệu | Owner phải dùng | Không thay bằng |
| --- | --- | --- |
| Chẩn đoán engine | Engine đã resolve | Một engine pointer tùy ý từ công cụ |
| Lượt tham quan | GameInstance của World hiện tại | GameInstance cửa sổ PIE đầu tiên |
| Khu hiện tại | World của probe | World tùy ý trong engine contexts |
| Chi tiết UI | LocalPlayer từ controller caller | PlayerController 0 cho mọi widget |

`ULocalPlayer::GetSubsystem` có accessor theo kiểu và biến thể static xử lý local player rỗng. Mẫu kiểm tra tường minh để trả lỗi tại đúng bước. [ULocalPlayer::GetSubsystem](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/ULocalPlayer/GetSubsystem)

Thiếu subsystem không được chữa bằng NewObject bản dự phòng: đó không phải instance của collection đang truy cập. Hãy kiểm tra world filter, module và binary.

### 6.4. Reader không sở hữu lifecycle của dịch vụ

Probe resolve lại trong mỗi lời gọi đồng bộ, không giữ pointer xuyên travel/callback. Cách này làm rõ owner và tránh cache lỗi thời; chưa có phép đo để tuyên bố nhanh hơn hay chậm hơn một cache được thiết kế đúng.

EndPlay chỉ đóng endpoint, không reset Session/Engine/LocalPlayer của chủ thể khác. Một reader bị xóa không được xóa dữ liệu của các reader còn sống. Nếu cần reset nghiệp vụ sớm, tạo API và caller có quyền rõ ràng; nếu cache/bind trong bản mở rộng, thêm invalidation và cleanup tương ứng.

### 6.5. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm gồm bốn tệp ở mục 5–6, dependency của module, controller debug, hai map đã lưu và hồ sơ từng ca ở mục 8. Baseline nhận GLASS/CERAMIC cùng lựa chọn Detailed; đầu ra không chỉ là tập mã mà còn là bộ ID E/S/W/P chứng minh chủ thể nào đang giữ chúng. Ca travel bắt đầu từ **A3**, không từ A7: khi tới Archive với cùng GameInstance/local player, chỉ World ID và tập theo World phải được tạo mới theo điều kiện B0.

Năm quyết định dưới đây cần giữ khi chỉnh sản phẩm:

| Lựa chọn | Vì sao chọn trong GalleryScopes | Đánh đổi và điểm cần đối chiếu |
| --- | --- | --- |
| Bốn owner, không bốn biến global | Mỗi loại state có ranh giới chung/riêng và reset khác nhau | Caller phải cung cấp đúng context; getter ngắn hơn không bù cho owner sai |
| Tập FName và bool theo giá trị | State không kéo dài quyền dùng Actor của map cũ; tập chống ghi trùng theo hợp đồng | Không lưu thứ tự tham quan hay persistence; thêm yêu cầu ấy cần mô hình khác |
| Probe resolve lại trong mỗi lời gọi | Endpoint của map mới lấy đúng World và local player hiện hành | Chỉ an toàn trong đoạn đồng bộ của mẫu; không giữ kết quả raw cho callback sau này |
| Tách Describe khỏi RecordEngineProbe | Thu bằng chứng không tự làm tăng số đang đo; q có thể được đọc nhiều lần | Người thử phải gửi lệnh tăng chủ động, không suy rằng mọi lần Inspect là một probe |
| Endpoint kết thúc mà không reset dịch vụ | Reader không được xóa dữ liệu của các reader còn sống | Reset nghiệp vụ cần API có quyền và phạm vi riêng, không giấu trong EndPlay |

**Ngoại lệ trước thao tác:** ResolveCore thất bại thì hàm ghi trả false trước khi chạm state dịch vụ. Với SetDetailedFor, còn phải qua đúng Controller/World/LocalPlayer và readiness của View; không thay caller thiếu bằng player 0. Hai hàm ghi khu từ chối UNKNOWN trước Sections.Add, trong khi ghi GLASS trùng trả true vì đó là tập. Vì vậy false và “số phần tử không tăng” không phải hai biểu hiện của cùng một lỗi.

Đây là chuỗi các lệnh độc lập, **không phải transaction nhiều scope**: nếu một driver mở rộng ghi Session thành công rồi ghi World thất bại, lệnh trước không được rollback tự động. Ghi kết quả từng lời gọi và dừng ca ở bước lệch đầu tiên; không công bố “cả hai chưa đổi” từ riêng bool của lệnh sau. Tràn bộ đếm cũng là nhánh từ chối có guard, không là ca đã được chạy bằng cách gọi hàng tỷ lần. Các nhánh này là hợp đồng đọc từ mã, chưa có chứng cứ runtime.

## 7. Tích hợp và điều khiển mà không dựa vào delay đoán mò

### 7.1. Chuẩn bị project

1. Thêm bốn tệp, đối chiếu module/export macro/generated include và dependency.
2. UHT/build trong môi trường thực; khi thêm UCLASS, khởi động lại editor với binary mới nếu collection chưa nhận lớp. Live Coding một lần chưa đủ chứng minh auto-instancing.
3. Tạo/lưu hai map, mỗi map đúng một GalleryScopeProbe.
4. Giữ bốn subsystem là native concrete class, không thêm Blueprint implementation trong ca này.
5. Tạo `BP_ScopeController`, gán PlayerController Class của GameMode dùng cho cả hai map.
6. Ghi launch mode: một người, hai PIE instance hay hai local player. Không đánh đồng ba cấu hình.

### 7.2. Driver Blueprint tối thiểu

Trong `BP_ScopeController`, tạo hàm tiện ích `FindProbeNow`:

- Gọi `Get Actor Of Class` với `GalleryScopeProbe` trong world hiện tại.
- Kiểm tra Is Valid; nếu thiếu, in `NO_PROBE_IN_CURRENT_MAP` và dừng lệnh.
- Trả reference chỉ dùng trong chuỗi gọi đồng bộ của lệnh ấy.
- Không lưu probe vào GameInstance hoặc biến static; mỗi map chỉ có một probe theo hợp đồng.

Tạo tám custom event debug trong controller như bảng sau. Gắn chúng với các phím thử riêng của project, tránh phím mà editor/engine đã chiếm; ví dụ có thể dùng 1–8 trong controller debug trống.

| Custom event debug | Chuỗi node sau FindProbeNow |
| --- | --- |
| Inspect | `DescribeCore` và `DescribeForPlayer(Self)` → Print String |
| EngineProbe | `RecordEngineProbe` → in bool và OutError |
| SessionGlass | `RememberForSession(GLASS)` → in bool và OutError |
| WorldGlass | `RememberForWorld(GLASS)` → in bool và OutError |
| DetailOn | `SetDetailedFor(Self, true)` → in bool và OutError |
| SessionCeramic | `RememberForSession(CERAMIC)` → in bool và OutError |
| WorldCeramic | `RememberForWorld(CERAMIC)` → in bool và OutError |
| TravelOtherMap | `Open Level` tới map còn lại trong ca một người |

Tạo thêm nhánh debug cho `UNKNOWN` và cho `SetDetailedFor(Self, false)` khi làm ca lỗi/splitscreen. Chúng không tự chạy trong baseline. Không đưa các lệnh debug này vào giao diện người chơi của sản phẩm mà chưa xem xét quyền và UX.

Nếu input không tới controller, trước hết xác nhận input bằng một Print String độc lập. Không quy lỗi cho subsystem từ việc chưa gọi được endpoint. Nếu endpoint trả `PROBE_NOT_ACTIVE` lúc setup, chờ tín hiệu gameplay thích hợp rồi thử lại có chủ ý; không thay mọi kiểm tra bằng một Delay cố định để che thứ tự khởi tạo.

Với UI thật, truyền controller sở hữu UI, không dùng `Get Player Controller 0` bên trong một thư viện dùng chung. Trong baseline một người, chọn người số 0 có thể tình cờ đúng; nó không chứng minh thiết kế đúng cho splitscreen.

### 7.3. Đọc log Init/Deinit đúng cách

Trace lifecycle in owner path và GUID của từng subsystem. Các giá trị GUID ở những lần chạy khác nhau không được ấn định trước trong bài. Ghi chúng thành `E0`, `S0`, `W0`, `P0` trong phiếu thử, kèm giá trị thực.

Đừng dùng số thứ tự tên map PIE như ID nghiệp vụ. Engine có thể thêm prefix vào tên map cho các world thử nghiệm. So sánh GUID và owner path giúp phân biệt instance; map path, WorldType và NetMode cho biết môi trường, không thay thế nhau.

Sự xuất hiện của log Deinit chỉ cho biết callback đã được gọi tới dòng đó. Nó chưa chứng minh tất cả bộ nhớ đã được giải phóng, mọi task mở rộng đã kết thúc hoặc một object đã bị GC thu hồi. Fixture không có các tài nguyên mở rộng ấy, nên không dùng nó làm bằng chứng shutdown cho hệ thống khác.

## 8. Ma trận nghiệm thu theo từng ranh giới

### 8.1. Baseline một người, một world, một game instance mới

Bắt đầu một phiên gameplay mới ở Garden. Chưa gọi lệnh sửa nào. Engine có thể đã chạy các lượt probe trước, nên đặt số đọc ban đầu là `q`, không mặc định q bằng 0.

| Mốc | Thao tác | Kỳ vọng ngay sau thao tác |
| --- | --- | --- |
| A0 | Inspect | Có E0/S0/W0/P0; Session `-`; World `-`; Detailed=false; Probes=q |
| A1 | EngineProbe một lần rồi Inspect | Probes=q+1; ba loại giá trị còn lại không đổi |
| A2 | SessionGlass rồi Inspect | Session GLASS; World vẫn `-`; Probes=q+1 |
| A3 | WorldGlass rồi DetailOn rồi Inspect | Session GLASS; World GLASS; Detailed=true |
| A4 | SessionGlass và WorldGlass lần nữa | Cả hai trả true nhưng tập vẫn chỉ GLASS |
| A5 | Gửi UNKNOWN vào từng hàm ghi khu, sau đó Inspect | Mỗi lệnh trả false/mã lỗi tương ứng; cả hai tập không đổi |
| A6 | SessionCeramic rồi Inspect | Session CERAMIC,GLASS; World chỉ GLASS |
| A7 | WorldCeramic rồi Inspect | Cả hai tập CERAMIC,GLASS; Probes vẫn q+1 |

Tên trong tập được sort để log ổn định; không suy thứ tự tham quan từ chuỗi đó. Nếu muốn biết thứ tự, cần cấu trúc dữ liệu và hợp đồng khác.

Không cộng mốc A7 vào mốc A0 của một ca khác. Mỗi hàng ở đây nối tiếp đúng các hàng trước; các ca B/C/D bên dưới lại có tiền điều kiện riêng.

### 8.2. Chuyển sang một World mới trong cùng GameInstance

Bắt đầu từ A3, không từ A7: Session=GLASS, World=GLASS, Detailed=true. Ghi ID trước khi chuyển, rồi dùng TravelOtherMap mở Archive. Đợi controller/probe của map mới phục vụ và gọi Inspect.

Điều kiện ca B là thao tác thực sự tạo world gameplay mới nhưng giữ game instance và local player của lượt ứng dụng. Nếu hệ thống travel khác thay cả các chủ thể đó, ghi lại; không ép bảng này lên một điều kiện khác.

| Dữ liệu | Kỳ vọng B0 sau travel | Lý do trong hợp đồng mẫu |
| --- | --- | --- |
| Engine | E0; Probes=q+1 | Không có engine lifecycle mới |
| Session | S0; GLASS | Cùng game instance |
| World | W1 khác W0; tập `-` | World mới tạo trạng thái riêng |
| LocalPlayer | P0; Detailed=true | Cùng local player vẫn tham gia |
| Probe | Actor của Archive | Resolve lại, không dùng probe Garden |

Sau B0, gọi `RememberForWorld(CERAMIC)` và `RememberForSession(CERAMIC)`. Kỳ vọng World=CERAMIC còn Session=CERAMIC,GLASS. Đây là bằng chứng phân biệt hai tập cùng thuật toán nhưng khác chủ sở hữu.

Nếu chỉ stream thêm một sublevel mà World ID không thay, không mong World set rỗng. Đó không phải thất bại của World subsystem; thao tác không vượt ranh giới được bảng B kiểm tra.

### 8.3. Dừng rồi mở PIE lại

Trong cùng editor/engine còn hoạt động, không unload module: Engine ID/counter có thể tiếp tục; Session, World và LocalPlayer của lượt mới có ID mới và state mặc định. Đối chiếu log để xác nhận điều kiện.

Nếu restart editor hoặc tạo lại engine subsystem, E thay và counter về mặc định là phù hợp. Không so một con số thiếu ngữ cảnh rồi gọi là lỗi reset.

### 8.4. Hai local player trong cùng GameInstance

Dùng ca riêng có A/B được tạo thành công trong cùng World, không thay bằng hai PIE client:

1. Đọc P_A/P_B: khác nhau, còn E/S/W giống nhau.
2. A đặt Detailed=true: B vẫn false.
3. B đặt false lần nữa: A vẫn true.
4. A ghi Session GLASS: B đọc cùng tập GLASS.

Nếu tiến độ phải riêng người, đổi owner/key và chính sách, không sửa cách in để che state chung. Xóa B rồi tạo người mới có thể tạo ID mới; chỉ số màn hình 1 không chứng minh cùng object.

### 8.5. Hai PIE instance và nhiều tiến trình

Hai PIE instance có S/W/P riêng; E có thể chung khi dùng cùng engine/process. Với nhiều tiến trình, không yêu cầu Engine counter chung vì fixture không có transport. Ghi process/owner path: hai q bằng nhau chưa chứng minh cùng state.

Hai local player cùng GameInstance chia Session theo chủ đích; hai GameInstance độc lập không chia Session. Đây là hai ca khác nhau.

### 8.6. Thiếu local player là một nhánh hợp lệ

Trên dedicated server, không có local player theo mô hình Epic công bố. Core subsystem cho world phù hợp vẫn là một vấn đề riêng. Endpoint core có thể mô tả dữ liệu nếu World/GameInstance/Engine đã được tạo đúng; `DescribeForPlayer` không có caller local thích hợp thì phải trả Unavailable.

Không thêm một local player giả trên dedicated server chỉ để làm ca UI chuyển xanh. Không đưa thiết lập UI cục bộ vào engine subsystem rồi coi đó là cách “hỗ trợ server”. Chọn lại trách nhiệm nếu chức năng thực tế là server-side.

### 8.7. Hồ sơ thực nghiệm không bịa kết quả

Giữ một phiếu cho từng ca:

```json
{
  "caseId": "B0",
  "engineBuildObserved": null,
  "launchMode": "single-player PIE, same game instance travel",
  "startMap": "L_GardenScopes",
  "targetMap": "L_ArchiveScopes",
  "beforeIds": null,
  "afterIds": null,
  "expected": {
    "sameEngine": true,
    "sameSession": true,
    "newWorld": true,
    "sameLocalPlayer": true,
    "sessionSections": ["GLASS"],
    "worldSections": [],
    "detailed": true
  },
  "build": "NOT RUN",
  "runtime": "NOT RUN",
  "observed": null
}
```

`null` nghĩa là chưa thu dữ liệu, không phải giá trị bằng không. Nếu build chưa thành công, giữ runtime NOT RUN. Nếu travel không đến map đích, lưu lỗi travel; chưa thể nghiệm thu lifetime của world đích từ phiên vẫn đang ở map nguồn.

### 8.8. Cổng nghiệm thu của đúng cấu hình

Ghi engine patch/build đầy đủ, target/configuration, process/launch mode, map và owner path cùng các GUID thực của lượt thử. Bảng này là kế hoạch **chưa chạy**, không thay dữ liệu quan sát bằng E0/S0/W0/P0 hoặc bằng các giá trị expected trong JSON.

| Cổng | Bằng chứng phải giữ | Hiện có |
| --- | --- | --- |
| Tích hợp và auto-instancing | Bốn tệp/dependency đúng module; UHT/build và lifecycle trace của đúng binary | NOT RUN |
| Baseline và từ chối | A0–A7 theo thứ tự; q đọc trước, bool/mã lỗi của từng lệnh, tập sau ghi trùng/UNKNOWN | NOT RUN |
| Qua World mới | Ca riêng từ A3, before/after E/S/W/P và bằng chứng đã tới Archive | NOT RUN |
| Đúng người cục bộ | Hai local player cùng GameInstance, P khác nhau; A đổi Detailed mà B không đổi | NOT RUN |
| PIE/process | Cấu hình số process và engine owner; phân biệt lượt PIE mới với engine restart | NOT RUN |
| Thiếu context và kết thúc | Nhánh không có local player hoặc world bị lọc được ghi đúng phạm vi; reader không tự reset dịch vụ | NOT RUN |

Build chưa đạt thì lưu lỗi đầu tiên và dừng các cổng runtime. Chỉ mở hai cửa sổ PIE không cung cấp bằng chứng cho splitscreen; một dedicated server không có local player cũng không là lỗi của dữ liệu core. Nếu travel không tới đích, chưa đủ điều kiện đối chiếu B0. Không tạo tay subsystem để chuyển một cổng Unavailable thành PASS, không sửa oracle để phù hợp một owner khác. Chỉ kết luận cho ca thực sự đã thực hiện, không suy từ Deinit rằng mọi task hoặc mọi allocation ngoài fixture đã được dọn.

## 9. Phụ thuộc và giới hạn mở rộng

### 9.1. Có service chưa đồng nghĩa gameplay đã sẵn sàng

Tách ba việc: collection đã tạo instance; dịch vụ đã chuẩn bị state của mình; các Actor/caller cần thiết đã đăng ký. Fixture không phụ thuộc Actor nên Initialize chỉ làm việc nội bộ. Registry thật cần hợp đồng register/ready, không quét Actor trong constructor rồi chữa thứ tự bằng delay.

### 9.2. Dependency chỉ trong cùng collection

Epic giới hạn `FSubsystemCollectionBase::InitializeDependency` trong cùng collection, gọi từ Initialize; nó không điều phối khởi động xuyên Engine → GameInstance → LocalPlayer. [InitializeDependency API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/FSubsystemCollectionBase/InitializeDependency)

Nếu có hai GameInstance subsystem phụ thuộc thật, xem xét dependency trong collection đó. Nếu World service cần chọn một local player, có thể nên để caller kết hợp kết quả thay vì tạo phụ thuộc ngược scope. Mẫu không có cross-scope dependency; từng lệnh ghi chỉ thay một miền.

### 9.3. Những khả năng chưa được cung cấp

Kế thừa subsystem không tự gọi phương thức của bạn mỗi frame, không tự tạo persistence, RPC hay đồng bộ liên tiến trình. Tùy chọn offline của local player cũng khác tiến độ mạng được server chấp nhận. Khi thêm tick, SaveGame, đổi người dùng, networking hoặc async, phải thiết kế quyền sửa, dữ liệu chia sẻ, readiness và cleanup riêng. Một superclass không thay cho các hợp đồng ấy.

## 10. Lỗi thường gặp và cách sửa

| Biểu hiện | Nguyên nhân có thể kiểm tra | Hệ quả | Hướng sửa cụ thể |
| --- | --- | --- | --- |
| Tiến độ lượt PIE trước xuất hiện ở lượt mới | Đặt state phiên trong Engine subsystem hoặc biến static | Các phiên độc lập dùng chung ngoài ý định | Đối chiếu Engine/Session ID; chuyển state về chủ thể thực sự |
| Đổi map làm mất tiến độ chuyến tham quan | Lưu nó ở World subsystem | Ranh giới reset quá ngắn | Giữ mã tiến độ trong GameInstance; map mới resolve phần biểu diễn |
| World set không reset khi stream một phòng | Nhầm sublevel với world mới | Bảng expected sai | Ghi World ID; thiết kế key/vòng đời khu nếu cần |
| Hai người splitscreen cùng đổi chú thích | Dùng Session hoặc luôn lấy player 0 | Tùy chọn bị áp sang người khác | Truyền controller sở hữu UI, resolve local player của nó |
| Server không lấy được local player | Yêu cầu UI áp vào dedicated/remote controller | Thêm fallback sai che thiếu ngữ cảnh | Từ chối có lý do; tách core khỏi chức năng cục bộ |
| Có null sau khi thêm lớp mới | Binary/module/class discovery chưa đúng hoặc world bị lọc | Tạo tay instance làm log khó hiểu hơn | Kiểm tra build, module, world type; không NewObject bản dự phòng |
| Registry world chứa Actor từ map cũ | Dịch vụ dài hạn giữ trực tiếp đối tượng ngắn hạn | Dữ liệu hết ý nghĩa dù địa chỉ có thể còn | Giữ ID/snapshot khi phù hợp; gỡ binding và resolve lại ở world mới |
| Xóa một probe làm dữ liệu cả phiên biến mất | Endpoint tự reset dịch vụ mà nó chỉ sử dụng | Reader vô tình chiếm quyền sở hữu | EndPlay chỉ đóng endpoint; reset nghiệp vụ bằng API riêng |
| Hai PIE cửa sổ có cùng engine counter | Chạy chung engine instance | Bị báo nhầm là lỗi cách ly Session | So cả S/W/P ID và launch mode, không chỉ một counter |
| Mở game ở tiến trình khác không chung counter | Không có transport giữa engine instance | Kỳ vọng global quá rộng | Chỉ đòi chia sẻ trong scope đã chọn |
| Getter làm số probe tăng | Trộn đọc trạng thái với lệnh chẩn đoán | UI refresh thay đổi dữ liệu đang đo | Giữ RecordEngineProbe riêng, Describe không ghi |
| Initialize tìm quầy nhưng danh sách rỗng | Nhầm lifecycle service với readiness gameplay | Setup phụ thuộc thứ tự ngẫu nhiên | Tạo hợp đồng register/ready, không thêm delay tùy tiện |
| Dùng InitializeDependency xuyên scope | Bỏ qua giới hạn collection | Thiết kế khởi tạo không hợp lệ | Đổi hướng phụ thuộc hoặc để caller kết hợp kết quả |
| Thấy Deinit rồi báo “không còn leak” | Trace bị coi như phép đo giải phóng mọi tài nguyên | Kết luận vượt bằng chứng | Báo đúng callback và dữ liệu đã dọn; đo bộ nhớ riêng nếu cần |

Đây là hướng điều tra, không phải chẩn đoán chỉ từ một dấu hiệu. Ghi điều kiện trước khi sửa.

## 11. Bài thực hành độc lập

Tự trả lời trước khi mở đáp án; các bài là ca độc lập.

### Bài 1. Chọn scope theo chủ thể

Một ứng dụng học âm nhạc có bốn nhu cầu:

1. Bộ đếm số lần công cụ nội bộ được mở trong engine instance hiện tại.
2. Danh sách bài nhạc đã nghe trong một lượt ứng dụng, qua nhiều map.
3. Danh sách loa đang đăng ký trong world.
4. Mức phóng to chữ của từng người chơi chia màn hình.

Chọn phạm vi ban đầu cho từng nhu cầu. Với mỗi lựa chọn, nêu một ranh giới khiến dữ liệu phải khác hoặc phải kết thúc. Không đề xuất persistence ngoài yêu cầu.

### Bài 2. Hai local player không phải hai phiên

Hai local player A/B ở cùng GameInstance và World. Ban đầu Session rỗng, cả hai Detailed=false. A gọi RememberForSession(GLASS), A đặt Detailed=true, B ghi CERAMIC vào World.

Ghi kết quả A và B cùng đọc được cho Session, World và Detailed. Sau đó giải thích điều gì cần đổi nếu yêu cầu mới là mỗi người có danh sách khu đã xem riêng.

### Bài 3. Đọc bằng chứng travel

Trước travel: E=e1, S=s1, W=w1, P=p1; Session=GLASS; World=GLASS; Detailed=true.

Sau thao tác: E=e1, S=s1, W=w1, P=p1; các giá trị không đổi. Người thử nói đã thêm một sublevel và kết luận “World subsystem không reset nên sai”.

Bạn chấp nhận hay bác kết luận? Cần một thao tác và bằng chứng nào để kiểm tra đúng ranh giới World mới?

### Bài 4. Getter tiện nhưng sai người

Một widget của B gọi thư viện dùng chung. Thư viện luôn tìm PlayerController 0 rồi lấy local player subsystem để sửa Detailed. Việc này chạy đúng trong demo một người.

Nêu lỗi của hợp đồng và đề xuất tham số caller cần truyền. Nêu ít nhất hai kiểm tra ngữ cảnh trước khi sửa, không chỉ thêm IsValid.

### Bài 5. Thiếu subsystem ở preview

Một công cụ preview dùng world không thuộc Game/PIE. GetSubsystem của world service trả null theo whitelist của bài. Đồng nghiệp đề nghị tạo một instance bằng NewObject để khỏi cần nhánh lỗi.

Phân tích vì sao đây không phải fallback tương đương. Nếu thực sự cần preview, phải quyết định và kiểm chứng điều gì thay vì chỉ tạo instance?

### Bài 6. Thêm nguồn sự kiện

Bạn mở rộng World subsystem thành danh sách quầy đang phát sự kiện và thêm timer định kỳ. Session subsystem cần báo cáo mã quầy qua travel, không cần Actor cũ.

Viết hợp đồng ngắn gồm: state theo world, state theo session, thời điểm ngắt nguồn công việc, loại dữ liệu chuyển qua ranh giới và điều không được kết luận chỉ từ log Deinit. Không cần triển khai timer/delegate.

## 12. Câu hỏi tự kiểm tra

1. “Chỉ có một instance cho mỗi owner” khác gì “một instance cho toàn ứng dụng ở mọi tiến trình”?
2. Vì sao Engine subsystem không phải lựa chọn mặc định cho tiến độ một lượt PIE?
3. Đổi sublevel có luôn tạo World subsystem mới không?
4. Khi nào hai local player của mẫu cùng nhìn Session set?
5. Vì sao một remote PlayerController không bảo đảm có LocalPlayer trên server?
6. Có thể giữ Actor cũ trong GameInstance chỉ để lưu trạng thái “đã xem” không?
7. Vì sao fixture tách Describe khỏi RecordEngineProbe?
8. Khi accessor trả null, điều gì phải được kiểm tra trước khi tạo thêm đối tượng?
9. InitializeDependency có giải quyết thứ tự khởi tạo giữa mọi scope không?
10. Một lần Init/Deinit đúng thứ tự có chứng minh fixture đã build và chạy trên engine của bạn không?

## 13. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài thực hành</summary>

**Bài 1.** Theo thứ tự: Engine, GameInstance, World, LocalPlayer. Bộ đếm công cụ không chia sẻ qua engine instance khác; danh sách nhạc kết thúc với lượt ứng dụng/GameInstance; registry loa không mang Actor world cũ sang world mới; cỡ chữ A không sửa cỡ chữ B. Đây là điểm bắt đầu theo yêu cầu, chưa phải thiết kế lưu bền hay đồng bộ tài khoản.

**Bài 2.** Cả hai đọc Session=GLASS và World=CERAMIC vì dùng cùng owner cho hai dịch vụ đó. A Detailed=true, B=false vì local player owner khác. Nếu danh sách khu phải riêng người, cần mô hình state được key/owned theo người thích hợp và chính sách vòng đời; không sửa getter để che việc tập đang dùng chung.

**Bài 3.** Bác kết luận. ID W không thay và thao tác chỉ thêm sublevel không chứng minh đã đi qua ranh giới world mới. Dùng ca travel thật tới map khác trong cùng GameInstance, ghi before/after World ID và điều kiện giữ S/P. Chỉ khi đủ tiền điều kiện mới áp bảng kỳ vọng B.

**Bài 4.** API giấu danh tính người yêu cầu; player 0 không đại diện mọi UI. Truyền controller sở hữu widget hoặc local player tường minh. Kiểm tra controller cùng World với endpoint, là local controller; local player cùng GameInstance; subsystem tồn tại/ready. IsValid chỉ kiểm tra một phần, không chứng minh đúng người.

**Bài 5.** Instance tạo tay không tham gia đúng collection mà accessor đang truy cập, cũng không tự có lifecycle/registration tương đương. Cần quyết định liệu preview có được hỗ trợ, state nào an toàn ở preview, owner nào và cách shutdown; thay whitelist nếu hợp lý rồi kiểm tra bằng đường auto-instancing thật. Hoặc giữ null là kết quả hợp lệ và UI báo không hỗ trợ.

**Bài 6.** World giữ các đăng ký quầy của nó, gỡ đúng timer/binding và ngừng nhận công việc khi scope kết thúc theo hợp đồng. Session chỉ giữ mã/snapshot cần báo cáo, không giữ Actor world cũ. Callback đến muộn phải bị chặn theo thế hệ/context nếu thiết kế cho phép async. Log Deinit chưa chứng minh task hoàn tất, Actor đã GC hay toàn game không còn leak.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Owner là ranh giới instance; nhiều owner hoặc nhiều tiến trình có thể có nhiều dịch vụ. Chữ global phải kèm phạm vi.
2. Engine có thể phục vụ nhiều lượt/cửa sổ; dữ liệu phiên cần owner ngắn hơn và riêng hơn.
3. Không. Xem World instance có đổi, đừng suy từ việc xuất hiện level mới.
4. Khi cùng GameInstance trong mẫu; mỗi LocalPlayer vẫn có View subsystem riêng.
5. LocalPlayer biểu diễn người cục bộ; remote controller không tạo người cục bộ tương ứng, dedicated server không có LocalPlayer.
6. Không nên dùng tham chiếu Actor như bản ghi đã xem. Lưu ID/giá trị và resolve phần biểu diễn mới phù hợp hơn với yêu cầu đó.
7. Đọc không được thay đổi số liệu đang quan sát; refresh UI không phải hành động probe.
8. Owner/context, world filter, thời điểm readiness, module và lớp/binary thực được load; không tự NewObject để che thiếu.
9. Không. API giới hạn dependency trong cùng collection, không là bộ sắp lịch xuyên scope.
10. Không. Đó là mô tả/kỳ vọng hoặc trace cần gắn môi trường thực. Build, runtime và coverage của các ca là chứng cứ riêng.

</details>

## 14. Checklist nghiệm thu

- [ ] Nêu được owner và ranh giới reset cho từng trường dữ liệu, không chỉ tên superclass.
- [ ] Chỉ ra ba instance core lấy từ cùng ngữ cảnh World/GameInstance.
- [ ] Chứng minh hai local player có View ID khác mà vẫn cùng S/W khi ở cùng lượt.
- [ ] Thử mã khu trùng và mã ngoài whitelist, đối chiếu trạng thái sau từng lệnh.
- [ ] Đối chiếu trace trước/sau travel bằng ID, không chỉ dựa vào tên map.
- [ ] Phân biệt travel tạo World mới với streaming sublevel trong World hiện có.
- [ ] Không giữ probe/controller/Actor map cũ trong dịch vụ dài hạn của fixture.
- [ ] Không reset dịch vụ chỉ vì một reader/endpoint EndPlay.
- [ ] Ghi launch mode/process trước khi kết luận Engine counter được dùng chung.
- [ ] Giữ NOT RUN cho ca chưa thực hiện; không chép expected sang observed.
- [ ] Dừng ở lỗi UHT/build đầu tiên trước khi nghiệm thu các cổng gameplay.
- [ ] Nêu rõ fixture không triển khai persistence, replication hoặc quyền quyết định gameplay.

## 15. Tài liệu tham khảo chính thức

1. [Programming Subsystems — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/programming-subsystems-in-unreal-engine?application_version=5.6): cơ chế tự tạo, lifecycle và access qua chủ thể.
2. [UEngineSubsystem — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/UEngineSubsystem?application_version=5.5): scope engine và vai trò module/collection.
3. [UGameInstanceSubsystem — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/UGameInstanceSubsystem?application_version=5.5): lớp nền, header và GameInstance chứa nó.
4. [UWorldSubsystem — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/UWorldSubsystem?application_version=5.5): world owner, world filter và các mốc world.
5. [ULocalPlayerSubsystem — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Subsystems/ULocalPlayerSubsystem?application_version=5.5): scope local player và thay PlayerController.
6. [UGameInstance — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/UGameInstance?application_version=5.5): vòng đời game instance, khác biệt standalone/PIE.
7. [ULocalPlayer — API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/ULocalPlayer?application_version=5.5): local player qua map, splitscreen, dedicated server và accessor.
8. [FSubsystemCollectionBase::InitializeDependency](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/FSubsystemCollectionBase/InitializeDependency): giới hạn cùng collection và thời điểm gọi.

Các trang GetSubsystem/InitializeDependency không ghim phiên bản đang hiển thị UE 5.9 khi đối chiếu; dùng để tra hợp đồng, không làm bằng chứng fixture đã build trên 5.9. Đối chiếu header engine đang dùng trước khi tích hợp. Các nguồn giải thích hợp đồng engine; toàn bộ GalleryScopes, GUID kiểm tra, tập khu và bảng ca thử là thiết kế học tập riêng, chưa phải sản phẩm đã được chạy kiểm chứng.
