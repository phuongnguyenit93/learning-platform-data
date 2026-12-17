# Tổ chức nội dung tải theo nhu cầu với Asset Manager và Primary Asset

> **Trọng tâm bài học:** Một danh mục biết tên bộ hiện vật không cần giữ toàn bộ mesh và ảnh của bộ ấy trong bộ nhớ. **Nguyên tắc cốt lõi:** Tách định danh nội dung, dữ liệu được khám phá, nhóm tài nguyên cần tải và quyền dùng kết quả; khi đổi lựa chọn, kết quả của yêu cầu cũ không được dựng lại quầy đã đóng.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt Primary Asset ID, đường dẫn asset, instance đã tải và một nhóm Asset Bundle.
2. Tạo Primary Data Asset có kiểu ID rõ ràng, hai nhóm tài nguyên và dữ liệu được kiểm tra trước sử dụng.
3. Cấu hình scan cho đúng loại asset, không nhầm thấy asset trong Content Browser với đã đăng ký vào Asset Manager.
4. Thiết kế luồng tải có thể hoàn tất sớm hoặc muộn, từ chối callback lỗi thời và kiểm tra riêng kết quả từng đích.
5. Dọn nơi dùng, tham chiếu mạnh và trạng thái quản lý theo đúng quyền sở hữu, không hứa giải phóng bộ nhớ tức thì.
6. Tách bằng chứng chạy trong Editor khỏi bằng chứng cook, packaged build và hiệu năng trên nền tảng đích.

## 1. Bài toán: quầy triển lãm thay nội dung theo lựa chọn

Trong chương **Dữ liệu gameplay** của module Unreal Engine với Blueprint và C++, ta xây một quầy chọn bộ GLASS hoặc PAPER. Catalog yêu cầu ảnh danh mục; Room yêu cầu mesh. Chỉ một bộ/một chế độ có quyền dùng tại một thời điểm.

**Mốc thiết kế:** project C++ thử nghiệm UE 5.6, module GalleryPacks, Standalone một người. API Asset Manager được đối chiếu tài liệu Epic 5.5; phải kiểm tra header engine thực. Toàn bộ source và oracle **chưa build hoặc chạy trong Unreal**.

Catalog giữ texture và hiển thị tên bằng TextRender, không dựng widget ảnh. Room hiển thị mesh và tên, không yêu cầu Catalog. Đây là ca nội dung game ảo, không triển khai mạng, SaveGame, DLC, Internet hoặc nhiều consumer. Thêm những khả năng ấy cần hợp đồng mới.

## 2. ID, object path và bundle

GalleryPack:DA_Glass là type/name; /Game/Gallery/Packs/DA_Glass.DA_Glass là object path. ID đúng cú pháp không chứng minh đã scan, loaded hoặc có trong packaged output.

Primary mô tả cách quản lý, không có nghĩa luôn loaded. Fixture dùng Data Asset instance, không Blueprint class; đổi kiểu lưu phải đổi scan/cách lấy object. [Asset Management — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6)

Catalog/Room là nhóm tải, không tự thành chunk/container phân phối. Secondary dependency vẫn cần audit; soft ở definition không khiến mọi dependency bên dưới thành soft.

## 3. Đồ thị cần thiết kế trước API

Trong GLASS, manager ánh xạ ID tới definition đã scan. Definition trỏ mềm tới ảnh/mesh theo nhóm; mesh có thể giữ dependency mạnh qua material. Trong Ready Room, quầy còn giữ definition/mesh và Display component giữ mesh:

```text
GalleryPack:DA_Glass -> đường dẫn đã đăng ký
DA_Glass --soft, Catalog--> T_GlassCatalog
DA_Glass --soft, Room-----> SM_Glass
SM_Glass -> dependency của mesh/material

Quầy -> DefinitionHeld
Quầy -> RoomMeshHeld
Quầy -> Display component -> SM_Glass
Asset Manager -> trạng thái primary load
```

Soft mô tả lựa chọn; UPROPERTY TObjectPtr giữ dữ liệu trong giai đoạn sử dụng. Bỏ một cạnh không xóa các cạnh khác. [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6)

### 3.1. Primary load không phải mọi streamable request

LoadPrimaryAsset dùng lifetime primary load của manager tới khi unload; không cần giữ return handle chỉ để duy trì load ấy. PreloadPrimaryAssets và streamable request có hợp đồng khác. Đặc biệt, no-work callback có thể chạy trước khi lời gọi trả và return handle có thể rỗng. Vì thế ghi quyền commit trước API, không ghi Loading sau nó. [LoadPrimaryAssets — UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/LoadPrimaryAssets?application_version=5.5)

### 3.2. Quyền unload là điều kiện tích hợp

Manager là singleton, không phải instance riêng từng widget. Ca này dành hai ID GalleryPack cho một chủ load/unload trong process. Weak guard chỉ chặn hai quầy cùng lớp; checkbox không phát hiện caller của feature khác.

Nhiều consumer cần coordinator quản lý lease và nhu cầu bundle, không dùng bool bLoaded cục bộ rồi coi đó là reference count toàn game. Không nhận quyền dọn một load đã có trước khi quầy bắt đầu.

## 4. Sản phẩm mẫu: quầy nội dung theo nhu cầu GalleryPackLab

### 4.1. Asset và dữ kiện cố định

| Asset instance | ID do lớp trả về | ExhibitCode | Title | CatalogImage | RoomMesh |
| --- | --- | --- | --- | --- | --- |
| DA_Glass | GalleryPack:DA_Glass | GLASS | Phòng thủy tinh | T_GlassCatalog | SM_Glass |
| DA_Paper | GalleryPack:DA_Paper | PAPER | Phòng giấy | T_PaperCatalog | SM_Paper |

Tạo hai Data Asset **instance** của lớp native UGalleryExhibitPack. Không tạo Blueprint class với tên DA_Glass rồi bật bHasBlueprintClasses để cố làm giống bảng. Các asset con dùng nội dung tự tạo hoặc được phép sử dụng; fixture không phụ thuộc một gói marketplace cụ thể.

Định nghĩa yêu cầu cả hai soft reference khác None, ngay cả khi lượt hiện tại chỉ tải Catalog. Đây là validation cấu trúc của một bộ hoàn chỉnh, không là xác nhận cả hai đích đã có trong bộ nhớ hoặc tồn tại trong bản đóng gói.

### 4.2. State của quầy

| Phase | Ý nghĩa | API ghi được phép |
| --- | --- | --- |
| Cold | Chưa hoàn thành BeginPlay hợp lệ | Không nhận yêu cầu |
| Idle | Chủ hợp lệ, không có bộ hiện hành | Request hoặc Clear |
| Loading | Đã nhận một yêu cầu, chưa có kết quả dùng được | Request thay thế hoặc Clear |
| Ready | Kết quả của đúng yêu cầu đã qua kiểm tra | Request hoặc Clear |
| Failed | Yêu cầu hiện hành không tạo được sản phẩm dùng được | Request mới hoặc Clear |
| Closed | Quầy đã EndPlay | Không nhận yêu cầu |

Failed do startup khác Failed của một yêu cầu: trường bOperational trong snapshot phân biệt hai tình huống. Không dùng riêng enum Failed để quyết định một nút Retry luôn hoạt động.

### 4.3. Những bất biến phải giữ

- Chỉ xử lý UObject và component trên game thread.
- Chỉ nhận hai tên asset trong whitelist và hai giá trị enum hợp lệ.
- ID mới phải có đường dẫn đăng ký trước khi bỏ bộ hiện tại.
- Mỗi yêu cầu được nhận cấp một generation dương mới; không wrap về 0.
- Callback chỉ commit nếu phase, ID, chế độ và generation còn khớp.
- Ready Catalog giữ ảnh, không đặt mesh; Ready Room giữ mesh, không giữ ảnh Catalog qua property của quầy.
- Clear bỏ nội dung hiện hành của quầy và yêu cầu bỏ primary load của đúng ID do quầy quản lý.
- Snapshot chỉ chứa giá trị, không xuất pointer để một view vô tình giữ bộ cũ.
- Không tự retry, không đợi đồng bộ, không cưỡng bức GC.
- Không xem số bool “held” là phép đo residency toàn engine hoặc thời điểm giải phóng RAM.

### 4.4. Luồng đầu-cuối

```mermaid
flowchart TD
    A["Chọn tên bộ và chế độ"] --> B{"Context, whitelist và scan đạt"}
    B -->|Không| C["Từ chối, giữ bộ đang dùng"]
    B -->|Có| D["Cấp generation mới"]
    D --> E["Dọn view và primary load cũ"]
    E --> F["Ghi ID, use và Loading"]
    F --> G["LoadPrimaryAsset với bundle đã chọn"]
    G --> H["Callback sớm hoặc muộn"]
    H --> I{"Ticket, ID, use còn hiện hành"}
    I -->|Không| J["Không commit callback cũ"]
    I -->|Có| K{"Định nghĩa và đích được chọn hợp lệ"}
    K -->|Không| L["Dọn phần hiện hành và Failed"]
    K -->|Có| M["Giữ bằng property và dựng view"]
    M --> N["Ready của đúng yêu cầu"]
    F -->|Clear hoặc EndPlay| O["Vô hiệu quyền commit"]
    N -->|Clear hoặc EndPlay| O
    O --> P["Bỏ nơi dùng, field mạnh và load do mình quản lý"]
```

Đường thất bại của B khác L: B chưa bỏ nội dung cũ; L xảy ra sau khi yêu cầu mới đã được chấp nhận và nội dung cũ đã bị dọn. Không hứa rollback ảnh cũ cho mọi lỗi tải.

## 5. Chuẩn bị project và scan

Dùng project C++ Blank riêng với module GalleryPacks. Đổi GALLERYPACKS_API theo macro module thật nếu tên khác, giữ header/generated include đồng bộ. Trong Build.cs hiện có, bảo đảm các dependency:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" });
```

Bốn tệp cần tích hợp:

```text
Public/GalleryExhibitPack.h
Private/GalleryExhibitPack.cpp
Public/GalleryPackBooth.h
Private/GalleryPackBooth.cpp
```

### 5.1. Asset instance và nội dung con

Sau build thật của lớp định nghĩa, tạo hai instance DA_Glass/DA_Paper trong /Game/Gallery/Packs, hai ảnh trong /Game/Gallery/Catalog và hai mesh trong /Game/Gallery/Display theo bảng mục 4.1. Dùng nội dung tự tạo hoặc có quyền sử dụng; không cần marketplace pack.

Không mở asset nặng rồi coi lượt gameplay sau đó là cold load. Editor có thể đã giữ nội dung; phép đo tải lạnh cần quy trình khác.

### 5.2. Primary Asset Types to Scan

Trong Project Settings → Game → Asset Manager, thêm một entry dành cho ca:

| Trường | Giá trị của fixture |
| --- | --- |
| Primary Asset Type | GalleryPack |
| Asset Base Class | GalleryExhibitPack |
| Has Blueprint Classes | False |
| Is Editor Only | False |
| Directories | /Game/Gallery/Packs |
| Rules: Cook Rule | Always Cook cho ca đóng gói cơ sở |
| Rules: Chunk ID | 0 cho ca cơ sở |
| Quy tắc riêng xung đột | Không có trong fixture |

Giá trị GalleryPack phải khớp hàm GetPrimaryAssetId của lớp, không lấy tên hiển thị “Bộ hiện vật” làm kiểu. Đường scan là thư mục package /Game, không phải H: hoặc Content/Gallery/Packs của Windows.

Giữ một entry scan rõ ràng. Sau sửa schema/metadata, build và mở/lưu lại Data Asset để cập nhật bundle, rồi chạy phiên mới.

Always Cook chỉ đơn giản hóa ca cơ sở; thay rules phải kiểm tra lại output/dependency.

### 5.3. Khám phá không phải tải

ListRegisteredPaths của quầy trả các đường dẫn mà Asset Manager biết cho loại GalleryPack. Nó không gọi LoadSynchronous hoặc LoadPrimaryAsset và không trả mảng UObject.

Nếu kết quả thiếu DA_Paper, xử lý cổng scan trước. Nếu kết quả có cả hai nhưng callback Room không resolve mesh, cổng scan đã khác cổng bundle/asset load. Nếu Editor chạy được mà packaged thiếu, cần kiểm tra cổng phân phối chứ không thay mesh pointer sang hard reference để vô tình che nguyên nhân.

## 6. Lớp Primary Data Asset

Lớp định nghĩa override type ID thành GalleryPack; schema và validation là thiết kế riêng. [UPrimaryDataAsset — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UPrimaryDataAsset?application_version=5.5)

### 6.1. GalleryExhibitPack.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Engine/DataAsset.h"
#include "GalleryExhibitPack.generated.h"

class UStaticMesh;
class UTexture2D;

UCLASS(BlueprintType)
class GALLERYPACKS_API UGalleryExhibitPack final
    : public UPrimaryDataAsset
{
    GENERATED_BODY()

public:
    static FPrimaryAssetType PackType();

    virtual FPrimaryAssetId GetPrimaryAssetId() const override;

    bool ValidateDefinition(FString& OutError) const;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Gallery")
    FName ExhibitCode;

    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category = "Gallery")
    FText Title;

    UPROPERTY(
        EditDefaultsOnly, BlueprintReadOnly, Category = "Gallery",
        meta = (AssetBundles = "Catalog"))
    TSoftObjectPtr<UTexture2D> CatalogImage;

    UPROPERTY(
        EditDefaultsOnly, BlueprintReadOnly, Category = "Gallery",
        meta = (AssetBundles = "Room"))
    TSoftObjectPtr<UStaticMesh> RoomMesh;
};
```

### 6.2. GalleryExhibitPack.cpp

```cpp
#include "GalleryExhibitPack.h"

FPrimaryAssetType UGalleryExhibitPack::PackType()
{
    return FPrimaryAssetType(FName(TEXT("GalleryPack")));
}

FPrimaryAssetId UGalleryExhibitPack::GetPrimaryAssetId() const
{
    return FPrimaryAssetId(PackType(), GetFName());
}

bool UGalleryExhibitPack::ValidateDefinition(FString& OutError) const
{
    OutError.Reset();

    if (ExhibitCode.IsNone())
    {
        OutError = TEXT("EMPTY_EXHIBIT_CODE");
        return false;
    }

    if (Title.IsEmpty())
    {
        OutError = TEXT("EMPTY_TITLE");
        return false;
    }

    if (CatalogImage.IsNull() || RoomMesh.IsNull())
    {
        OutError = TEXT("MISSING_SOFT_REFERENCE");
        return false;
    }

    return true;
}
```

Validation không gọi Get trên cả hai đích để kiểm tra chúng “phải đã loaded”. Nếu làm vậy, yêu cầu Catalog sẽ đòi Room có sẵn, phá đúng sự tách nhóm mà bài muốn dạy.

Tên asset là phần Name của ID trong thiết kế này. Đổi DA_Glass thành DA_GlassV2 làm ID thay đổi; nếu ID đã lưu trong dữ liệu lâu dài, cần kế hoạch migration/redirect phù hợp. Không gọi “ID bền vĩnh viễn” chỉ vì nó không phải raw path. Fixture chưa có persistence nên whitelist được sửa theo đặc tả khi đổi tên, không tự tìm asset gần giống.

## 7. Quầy: quyền tải, quyền áp dụng và snapshot

### 7.1. GalleryPackBooth.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Engine/AssetManagerTypes.h"
#include "GalleryPackBooth.generated.h"

class UAssetManager;
class UGalleryExhibitPack;
class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;
class UTexture2D;

UENUM(BlueprintType)
enum class EGalleryPackUse : uint8
{
    Catalog,
    Room
};

UENUM(BlueprintType)
enum class EGalleryPackPhase : uint8
{
    Cold,
    Idle,
    Loading,
    Ready,
    Failed,
    Closed
};

USTRUCT(BlueprintType)
struct FGalleryPackSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly)
    EGalleryPackPhase Phase = EGalleryPackPhase::Cold;

    UPROPERTY(BlueprintReadOnly)
    EGalleryPackUse Use = EGalleryPackUse::Catalog;

    UPROPERTY(BlueprintReadOnly)
    int32 Generation = 0;

    UPROPERTY(BlueprintReadOnly)
    bool bOperational = false;

    UPROPERTY(BlueprintReadOnly)
    bool bOwnsProcessSlot = false;

    UPROPERTY(BlueprintReadOnly)
    FString ManagedId;

    UPROPERTY(BlueprintReadOnly)
    FName RequestedBundle;

    UPROPERTY(BlueprintReadOnly)
    FName DisplayCode;

    UPROPERTY(BlueprintReadOnly)
    FString DisplayTitle;

    UPROPERTY(BlueprintReadOnly)
    bool bDefinitionHeld = false;

    UPROPERTY(BlueprintReadOnly)
    bool bCatalogImageHeld = false;

    UPROPERTY(BlueprintReadOnly)
    bool bRoomMeshHeld = false;

    UPROPERTY(BlueprintReadOnly)
    bool bDisplayHasMesh = false;

    UPROPERTY(BlueprintReadOnly)
    FString Diagnostic;
};

UCLASS()
class GALLERYPACKS_API AGalleryPackBooth final : public AActor
{
    GENERATED_BODY()

public:
    AGalleryPackBooth();

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool RequestPack(
        FName AssetName,
        EGalleryPackUse RequestedUse,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Gallery")
    bool ClearPack(FString& OutError);

    UFUNCTION(BlueprintPure, Category = "Gallery")
    FGalleryPackSnapshot ReadState() const;

    UFUNCTION(BlueprintPure, Category = "Gallery")
    TArray<FString> ListRegisteredPaths() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<UStaticMeshComponent> Display;

    UPROPERTY(VisibleAnywhere, Category = "Gallery")
    TObjectPtr<UTextRenderComponent> Caption;

    UPROPERTY(EditDefaultsOnly, Category = "Gallery")
    bool bAcknowledgeExclusiveGalleryPackOwnership = false;

private:
    UAssetManager* ResolveForCommand(FString& OutError) const;

    static bool IsAllowedName(FName AssetName);
    static bool IsAllowedUse(EGalleryPackUse RequestedUse);
    static FName BundleFor(EGalleryPackUse RequestedUse);
    static FName CodeForName(FName AssetName);

    void DropManagedContent(UAssetManager* Manager);
    void FailCurrent(const FString& Reason);

    void OnPrimaryLoaded(
        int32 Ticket,
        FPrimaryAssetId ExpectedId,
        EGalleryPackUse ExpectedUse);

    UPROPERTY(Transient)
    TObjectPtr<UGalleryExhibitPack> DefinitionHeld;

    UPROPERTY(Transient)
    TObjectPtr<UTexture2D> CatalogImageHeld;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> RoomMeshHeld;

    FPrimaryAssetId ManagedId;
    FName RequestedBundle;
    FName DisplayCode;
    FString DisplayTitle;
    FString Diagnostic = TEXT("NOT_STARTED");

    EGalleryPackUse CurrentUse = EGalleryPackUse::Catalog;
    EGalleryPackPhase Phase = EGalleryPackPhase::Cold;

    int32 Generation = 0;
    bool bOperational = false;
    bool bEndingPlay = false;
    bool bInCommand = false;
};
```

### 7.2. GalleryPackBooth.cpp — khởi tạo và ownership

```cpp
#include "GalleryPackBooth.h"
#include "GalleryExhibitPack.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "Templates/UnrealTemplate.h"

namespace
{
    TWeakObjectPtr<AGalleryPackBooth> GGalleryPackProcessOwner;
}

AGalleryPackBooth::AGalleryPackBooth()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(
        TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);

    Display = CreateDefaultSubobject<UStaticMeshComponent>(
        TEXT("Display"));
    Display->SetupAttachment(SceneRoot);
    Display->SetMobility(EComponentMobility::Movable);
    Display->SetCollisionEnabled(ECollisionEnabled::NoCollision);

    Caption = CreateDefaultSubobject<UTextRenderComponent>(
        TEXT("Caption"));
    Caption->SetupAttachment(SceneRoot);
    Caption->SetRelativeLocation(FVector(0.0, 0.0, 150.0));
    Caption->SetWorldSize(24.0f);
    Caption->SetText(FText::GetEmpty());
}

bool AGalleryPackBooth::IsAllowedName(FName AssetName)
{
    return AssetName == FName(TEXT("DA_Glass"))
        || AssetName == FName(TEXT("DA_Paper"));
}

bool AGalleryPackBooth::IsAllowedUse(
    EGalleryPackUse RequestedUse)
{
    return RequestedUse == EGalleryPackUse::Catalog
        || RequestedUse == EGalleryPackUse::Room;
}

FName AGalleryPackBooth::BundleFor(
    EGalleryPackUse RequestedUse)
{
    return RequestedUse == EGalleryPackUse::Catalog
        ? FName(TEXT("Catalog"))
        : FName(TEXT("Room"));
}

FName AGalleryPackBooth::CodeForName(FName AssetName)
{
    return AssetName == FName(TEXT("DA_Glass"))
        ? FName(TEXT("GLASS"))
        : FName(TEXT("PAPER"));
}

void AGalleryPackBooth::BeginPlay()
{
    Super::BeginPlay();

    UWorld* World = GetWorld();
    UAssetManager* Manager = UAssetManager::GetIfInitialized();

    if (!IsInGameThread() || !World
        || World->GetNetMode() != NM_Standalone)
    {
        Phase = EGalleryPackPhase::Failed;
        Diagnostic = TEXT("REQUIRES_STANDALONE_GAME_THREAD");
        return;
    }

    if (!bAcknowledgeExclusiveGalleryPackOwnership)
    {
        Phase = EGalleryPackPhase::Failed;
        Diagnostic = TEXT("EXCLUSIVE_OWNERSHIP_NOT_ACKNOWLEDGED");
        return;
    }

    if (!::IsValid(Manager))
    {
        Phase = EGalleryPackPhase::Failed;
        Diagnostic = TEXT("ASSET_MANAGER_UNAVAILABLE");
        return;
    }

    if (GGalleryPackProcessOwner.IsValid())
    {
        Phase = EGalleryPackPhase::Failed;
        Diagnostic = TEXT("ANOTHER_BOOTH_OWNS_PROCESS_SLOT");
        return;
    }

    const FName Names[] = {
        FName(TEXT("DA_Glass")),
        FName(TEXT("DA_Paper"))
    };

    for (FName Name : Names)
    {
        const FPrimaryAssetId Id(
            UGalleryExhibitPack::PackType(), Name);

        if (!Manager->GetPrimaryAssetPath(Id).IsValid())
        {
            Phase = EGalleryPackPhase::Failed;
            Diagnostic = TEXT("EXPECTED_ID_NOT_REGISTERED: ")
                + Id.ToString();
            return;
        }

        const bool bHasPendingOrCurrent =
            Manager->GetPrimaryAssetHandle(
                Id, false, nullptr).IsValid()
            || Manager->GetPrimaryAssetHandle(
                Id, true, nullptr).IsValid();

        if (bHasPendingOrCurrent)
        {
            Phase = EGalleryPackPhase::Failed;
            Diagnostic = TEXT("PREEXISTING_MANAGER_LOAD: ")
                + Id.ToString();
            return;
        }
    }

    GGalleryPackProcessOwner = this;
    bOperational = true;
    Phase = EGalleryPackPhase::Idle;
    Diagnostic = TEXT("IDLE");
}

UAssetManager* AGalleryPackBooth::ResolveForCommand(
    FString& OutError) const
{
    OutError.Reset();

    if (!IsInGameThread())
    {
        OutError = TEXT("NOT_GAME_THREAD");
        return nullptr;
    }

    if (!bOperational || bEndingPlay)
    {
        OutError = TEXT("BOOTH_NOT_OPERATIONAL");
        return nullptr;
    }

    if (bInCommand)
    {
        OutError = TEXT("REENTRANT_COMMAND");
        return nullptr;
    }

    const UWorld* World = GetWorld();
    if (!World || World->GetNetMode() != NM_Standalone
        || GGalleryPackProcessOwner.Get() != this)
    {
        OutError = TEXT("CONTEXT_OR_OWNER_CHANGED");
        return nullptr;
    }

    UAssetManager* Manager = UAssetManager::GetIfInitialized();
    if (!::IsValid(Manager))
    {
        OutError = TEXT("ASSET_MANAGER_UNAVAILABLE");
        return nullptr;
    }

    return Manager;
}
```

Guard GGalleryPackProcessOwner là weak. Nó không giữ quầy sống sau khi World kết thúc. Khi lỗi startup xảy ra trước khi cấp ownership, quầy không được tự unload hai ID để “làm sạch”, vì nó chưa có quyền với các load đã có trước.

### 7.3. GalleryPackBooth.cpp — nhận và thay yêu cầu

```cpp
bool AGalleryPackBooth::RequestPack(
    FName AssetName,
    EGalleryPackUse RequestedUse,
    FString& OutError)
{
    UAssetManager* Manager = ResolveForCommand(OutError);
    if (!Manager)
    {
        return false;
    }

    if (!IsAllowedName(AssetName)
        || !IsAllowedUse(RequestedUse))
    {
        OutError = TEXT("NAME_OR_USE_NOT_ALLOWED");
        return false;
    }

    const FPrimaryAssetId NextId(
        UGalleryExhibitPack::PackType(), AssetName);

    if (!Manager->GetPrimaryAssetPath(NextId).IsValid())
    {
        OutError = TEXT("ID_NOT_REGISTERED");
        return false;
    }

    if (Generation == MAX_int32)
    {
        OutError = TEXT("GENERATION_EXHAUSTED");
        return false;
    }

    TGuardValue<bool> CommandGuard(bInCommand, true);

    const int32 Ticket = ++Generation;
    DropManagedContent(Manager);

    ManagedId = NextId;
    CurrentUse = RequestedUse;
    RequestedBundle = BundleFor(RequestedUse);
    Phase = EGalleryPackPhase::Loading;
    Diagnostic = TEXT("LOADING");

    TArray<FName> Bundles;
    Bundles.Add(RequestedBundle);

    Manager->LoadPrimaryAsset(
        NextId,
        Bundles,
        FStreamableDelegate::CreateUObject(
            this,
            &AGalleryPackBooth::OnPrimaryLoaded,
            Ticket,
            NextId,
            RequestedUse),
        0);

    return true;
}

void AGalleryPackBooth::DropManagedContent(
    UAssetManager* Manager)
{
    const FPrimaryAssetId PreviousId = ManagedId;

    ManagedId = FPrimaryAssetId();
    RequestedBundle = NAME_None;

    if (::IsValid(Display))
    {
        Display->SetStaticMesh(nullptr);
    }
    if (::IsValid(Caption))
    {
        Caption->SetText(FText::GetEmpty());
    }

    RoomMeshHeld = nullptr;
    CatalogImageHeld = nullptr;
    DefinitionHeld = nullptr;
    DisplayCode = NAME_None;
    DisplayTitle.Reset();

    if (::IsValid(Manager) && PreviousId.IsValid())
    {
        Manager->UnloadPrimaryAsset(PreviousId);
    }
}

void AGalleryPackBooth::FailCurrent(const FString& Reason)
{
    DropManagedContent(UAssetManager::GetIfInitialized());
    Phase = EGalleryPackPhase::Failed;
    Diagnostic = Reason;
}
```

RequestPack trả true nghĩa đã nhận yêu cầu; nó không có nghĩa mesh đã hiện hoặc tải thành công. Nếu callback hoàn tất sớm, ReadState ngay sau lời gọi có thể đã Ready hoặc Failed; nếu chưa, là Loading. Cả hai thời điểm đều phù hợp, miễn đầu ra được phân loại đúng.

Mỗi Request hợp lệ, kể cả cùng ID/use, đều dọn và cấp thế hệ mới. Fixture không có cache-hit bỏ qua generation.

### 7.4. GalleryPackBooth.cpp — callback và commit

```cpp
void AGalleryPackBooth::OnPrimaryLoaded(
    int32 Ticket,
    FPrimaryAssetId ExpectedId,
    EGalleryPackUse ExpectedUse)
{
    if (!IsInGameThread())
    {
        return;
    }

    if (bEndingPlay || !bOperational
        || GGalleryPackProcessOwner.Get() != this
        || Phase != EGalleryPackPhase::Loading
        || Ticket != Generation
        || ExpectedId != ManagedId
        || ExpectedUse != CurrentUse)
    {
        return;
    }

    UAssetManager* Manager = UAssetManager::GetIfInitialized();
    if (!::IsValid(Manager))
    {
        FailCurrent(TEXT("MANAGER_MISSING_AT_COMPLETION"));
        return;
    }

    UGalleryExhibitPack* Definition =
        Manager->GetPrimaryAssetObject<UGalleryExhibitPack>(
            ExpectedId);

    if (!::IsValid(Definition)
        || Definition->GetPrimaryAssetId() != ExpectedId)
    {
        FailCurrent(TEXT("PRIMARY_OBJECT_MISSING_OR_WRONG_TYPE"));
        return;
    }

    FString Error;
    if (!Definition->ValidateDefinition(Error))
    {
        FailCurrent(TEXT("INVALID_DEFINITION: ") + Error);
        return;
    }

    if (Definition->ExhibitCode
        != CodeForName(ExpectedId.PrimaryAssetName))
    {
        FailCurrent(TEXT("EXHIBIT_CODE_MISMATCH"));
        return;
    }

    UTexture2D* Image = nullptr;
    UStaticMesh* Mesh = nullptr;

    if (ExpectedUse == EGalleryPackUse::Catalog)
    {
        Image = Definition->CatalogImage.Get();
        if (!::IsValid(Image))
        {
            FailCurrent(TEXT("CATALOG_IMAGE_NOT_RESOLVED"));
            return;
        }
    }
    else
    {
        Mesh = Definition->RoomMesh.Get();
        if (!::IsValid(Mesh))
        {
            FailCurrent(TEXT("ROOM_MESH_NOT_RESOLVED"));
            return;
        }
    }

    if (!::IsValid(Display) || !::IsValid(Caption))
    {
        FailCurrent(TEXT("VIEW_COMPONENT_MISSING"));
        return;
    }

    DefinitionHeld = Definition;
    CatalogImageHeld = Image;
    RoomMeshHeld = Mesh;

    Display->SetStaticMesh(Mesh);
    if (Display->GetStaticMesh() != Mesh)
    {
        FailCurrent(TEXT("DISPLAY_MESH_POSTCONDITION_FAILED"));
        return;
    }

    DisplayCode = Definition->ExhibitCode;
    DisplayTitle = Definition->Title.ToString();
    Caption->SetText(Definition->Title);

    Phase = EGalleryPackPhase::Ready;
    Diagnostic = ExpectedUse == EGalleryPackUse::Catalog
        ? TEXT("READY_CATALOG")
        : TEXT("READY_ROOM");
}
```

GetPrimaryAssetObject truy cập object trong bộ nhớ; nó không là một lệnh tải thay thế khi trả null. Phiên bản template cần include định nghĩa đầy đủ của UGalleryExhibitPack tại .cpp. [GetPrimaryAssetObject — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/GetPrimaryAssetObject/2?application_version=5.5)

Callback kiểm tra asset chính rồi kiểm tra đích của bundle được yêu cầu. Một delegate báo đã hoàn tất công việc không bảo đảm nội dung đáp ứng schema hoặc mọi đường soft đều resolve. Không thêm LoadSynchronous vào nhánh thiếu ảnh để làm ca Catalog trông thành công; điều đó che cổng bundle hoặc cook sai.

Trong callback cũ bị bỏ qua, không gọi UnloadPrimaryAsset(ExpectedId). Nếu yêu cầu mới đang dùng lại chính ID đó, một cleanup “tốt bụng” của thế hệ cũ có thể phá primary load hiện hành. Việc dọn load cũ nằm tại thao tác thay yêu cầu do chủ thực hiện; callback hết quyền chỉ ngừng áp dụng.

### 7.5. GalleryPackBooth.cpp — dọn, đọc và kết thúc

```cpp
bool AGalleryPackBooth::ClearPack(FString& OutError)
{
    UAssetManager* Manager = ResolveForCommand(OutError);
    if (!Manager)
    {
        return false;
    }

    TGuardValue<bool> CommandGuard(bInCommand, true);

    if (Generation < MAX_int32)
    {
        ++Generation;
    }

    DropManagedContent(Manager);
    Phase = EGalleryPackPhase::Idle;
    Diagnostic = TEXT("IDLE_AFTER_CLEAR");
    return true;
}

FGalleryPackSnapshot AGalleryPackBooth::ReadState() const
{
    FGalleryPackSnapshot Result;
    Result.Phase = Phase;
    Result.Use = CurrentUse;
    Result.Generation = Generation;
    Result.bOperational = bOperational && !bEndingPlay;
    Result.bOwnsProcessSlot =
        GGalleryPackProcessOwner.Get() == this;
    Result.ManagedId = ManagedId.IsValid()
        ? ManagedId.ToString()
        : FString();
    Result.RequestedBundle = RequestedBundle;
    Result.DisplayCode = DisplayCode;
    Result.DisplayTitle = DisplayTitle;
    Result.bDefinitionHeld = ::IsValid(DefinitionHeld.Get());
    Result.bCatalogImageHeld =
        ::IsValid(CatalogImageHeld.Get());
    Result.bRoomMeshHeld = ::IsValid(RoomMeshHeld.Get());
    Result.bDisplayHasMesh =
        ::IsValid(Display.Get())
        && Display->GetStaticMesh() != nullptr;
    Result.Diagnostic = Diagnostic;
    return Result;
}

TArray<FString> AGalleryPackBooth::ListRegisteredPaths() const
{
    TArray<FString> Result;
    FString Error;
    UAssetManager* Manager = ResolveForCommand(Error);
    if (!Manager)
    {
        Result.Add(TEXT("UNAVAILABLE: ") + Error);
        return Result;
    }

    TArray<FSoftObjectPath> Paths;
    Manager->GetPrimaryAssetPathList(
        UGalleryExhibitPack::PackType(), Paths);

    for (const FSoftObjectPath& Path : Paths)
    {
        Result.Add(Path.ToString());
    }

    Result.Sort();
    return Result;
}

void AGalleryPackBooth::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    bOperational = false;
    Phase = EGalleryPackPhase::Closed;

    if (Generation < MAX_int32)
    {
        ++Generation;
    }

    DropManagedContent(UAssetManager::GetIfInitialized());
    Diagnostic = TEXT("CLOSED");

    if (GGalleryPackProcessOwner.Get() == this)
    {
        GGalleryPackProcessOwner.Reset();
    }

    Super::EndPlay(EndPlayReason);
}
```

Clear gọi lặp vẫn an toàn về quyền dùng, nhưng generation có thể tăng. Tính gọi lặp không có nghĩa snapshot giống từng byte. Khi generation đã đạt MAX_int32, Clear vẫn dọn và phase Idle; yêu cầu mới bị từ chối thay vì quay vòng. Callback cũ cũng bị chặn bởi phase và ID đã rỗng.

EndPlay là điểm bỏ quyền của fixture, không là một lời hứa rằng mọi I/O trong engine đã dừng hay mọi texture đã trả bộ nhớ về hệ điều hành. Nếu Asset Manager không còn hợp lệ lúc teardown, mã vẫn dọn các field và nơi dùng của quầy; nó không tự tạo manager mới để cố unload trong shutdown.

## 8. Đọc đúng các cam kết của hiện thực

Request bị từ chối trước load giữ bộ cũ; lỗi sau khi nhận yêu cầu đưa Failed mà không rollback bộ cũ. Muốn current tiếp tục hiển thị trong lúc pending tải phải thiết kế hai miền state.

Definition chỉ đọc; state người xem không ghi vào Data Asset dùng chung. Snapshot chỉ xuất giá trị. Thêm cache mạnh hoặc brush UMG là thêm cạnh giữ ngoài quầy và phải sửa phép kiểm tra cleanup.

### 8.1. Bàn giao ca đầu-cuối và nhánh từ chối

Bộ sản phẩm hoàn chỉnh gồm bốn tệp native ở mục 5–7, hai Data Asset instance, bốn asset con của bảng 4.1, entry scan đã lưu, map và driver ở mục 9, cùng hồ sơ A01–A18. Source không tạo sẵn các asset ấy. Baseline nhận lần lượt GLASS/Catalog, GLASS/Room và PAPER/Room; sau yêu cầu sai tên, PAPER phải vẫn hiện hành, rồi hai Clear đưa quầy về Idle. Đầu ra cần bàn giao là bool/error, snapshot theo từng mốc và cấu hình thực, không chỉ một ảnh mesh cuối. Các giá trị này vẫn là oracle, chưa có binary hoặc lượt chạy Unreal được nghiệm thu.

| Quyết định | Vì sao chọn trong GalleryPackLab | Đánh đổi cần giữ khi mở rộng |
| --- | --- | --- |
| ID và scan tách khỏi object đã tải | Danh mục có thể liệt kê bộ trước khi cần mesh/ảnh; mỗi cổng có dữ kiện riêng để chẩn đoán | ID không bảo đảm package tồn tại trong output; đổi tên asset cần xem lại whitelist và dữ liệu tham chiếu |
| Hai bundle cho hai nhu cầu trình bày | Catalog không cần giữ mesh qua quầy, Room không cần giữ ảnh qua property Catalog | Không cam kết dependency vật lý độc lập; material của mesh có thể kéo ảnh ngoài dự định |
| Công bố ticket/ID/use/Loading trước API | Callback có thể chạy trước khi lời gọi load trả; trạng thái sẵn sàng không bị ghi ngược thành Loading | Caller không được đòi quan sát được Loading sau mọi Request=true |
| Chọn lifetime primary load, một chủ unload | Quyền dọn rõ trong fixture và không phụ thuộc return handle cục bộ | Checkbox/weak guard không tạo broker toàn game; nhiều consumer phải có chính sách lease riêng |
| Snapshot chỉ chứa giá trị | View đọc tên/cờ mà không vô tình thêm holder tới bộ cũ | Cờ held chỉ phủ các field đã biết; không thay audit residency hoặc phép đo RAM |

**Từ chối trước và sau nhận yêu cầu:** ResolveForCommand, whitelist, enum, path và miền generation được kiểm tra trước khi DropManagedContent. Unknown bị từ chối thì bộ cũ còn theo hợp đồng. Nhưng một path đã đăng ký chưa chứng minh object đúng schema: A11/A12 bị nhận rồi Failed trong callback, sau khi bộ cũ đã được dọn. FailCurrent bỏ ManagedId/bundle và các nơi giữ của yêu cầu thất bại; nó không khôi phục GLASS từ trước. Giữ diagnostic cùng bool/phase, không áp quy tắc “false mới là thất bại” hoặc “mọi lỗi đều rollback”.

**Biên quan sát và kết thúc:** Clear trả true không xác nhận tất cả asset đã ra khỏi bộ nhớ; Use trong snapshot vẫn là giá trị chế độ gần nhất, chỉ có nghĩa về nội dung hiện hành khi đọc cùng phase/ManagedId. EndPlay thu quyền commit trước dọn, không nhận là API hủy mọi công việc I/O. Nếu không resolve được manager lúc shutdown, ghi giới hạn của môi trường chứ không tự khởi tạo manager mới. Không đọc lại quầy đã hết vòng đời để tạo một snapshot có vẻ đầy đủ.

## 9. Dựng level và bộ điều khiển thử

### 9.1. Cấu hình asset và map

Build/UHT bốn tệp trước khi tạo các asset instance. Lưu definition, soft references và entry scan; không đặt hard reference tới hai bộ trên GameMode hoặc level.

Tạo BP_GalleryPackBooth, bật xác nhận độc quyền sau khi rà các caller load/unload khác. Display không có mesh/material override mặc định kéo nội dung hai bộ. Đặt đúng một quầy trong L_GalleryPackLab, cùng camera cố định, đèn và nền không phụ thuộc GLASS/PAPER.

Chọn PlayerController driver trong GameMode của map. Chạy Standalone một người, không thêm World thử khác cùng process. Setup đạt khi snapshot Idle, operational/owner=true, ManagedId rỗng và các cờ held=false; TextRender trống một mình không chứng minh setup đạt.

### 9.2. Graph driver đủ để thao tác

Trong BP_GalleryPackController, tạo biến Booth kiểu AGalleryPackBooth object reference, gán từ một graph BeginPlay có giới hạn:

- Get All Actors Of Class chỉ dùng cho setup ca nhỏ.
- Nếu count khác 1: in SETUP_EXPECTED_ONE_BOOTH và không bật input của driver.
- Nếu đúng 1 và cùng World: lưu Booth, gọi ReadState.
- Không tự tạo thêm quầy khi không tìm thấy.
- Không dùng Delay rồi mặc định readiness đã đúng.

Tạo custom event DumpState. Nó gọi ReadState, Break FGalleryPackSnapshot và in một dòng có phase, generation, ManagedId, bundle, code, ba cờ held, cờ display và diagnostic. In các giá trị thật; không hard-code READY_ROOM vào log chỉ vì vừa bấm phím Room.

Các event điều khiển:

| Phím thử | Lời gọi |
| --- | --- |
| 1 | RequestPack(DA_Glass, Catalog) |
| 2 | RequestPack(DA_Glass, Room) |
| 3 | RequestPack(DA_Paper, Catalog) |
| 4 | RequestPack(DA_Paper, Room) |
| C | ClearPack |
| Q | ListRegisteredPaths rồi in từng phần tử |
| P | DumpState |
| X | RequestPack(DA_Unknown, Catalog), chỉ cho ca từ chối |

Sau mỗi lời gọi có bool, in bool và OutError, rồi DumpState. Lần Dump ngay sau Request có thể là Loading, Ready hoặc Failed. Người thử dùng P để đọc lại, không viết vòng while chặn game thread đợi Ready.

Fixture không có event Ready ra Blueprint. Đây là lựa chọn giảm bề mặt side effect trong callback, không khẳng định polling là thiết kế UI tốt nhất. Một view sản phẩm có thể thêm thông báo sau commit, nhưng phải xử lý late subscriber, reentrancy và hủy đăng ký riêng.

### 9.3. Một vòng sử dụng baseline

Bắt đầu từ ca sạch đã setup:

1. Bấm Q, giữ kết quả path của hai Data Asset.
2. Bấm 1, đợi bằng quan sát cho tới phase cuối của yêu cầu; không đặt thời hạn tải cố định trong expected.
3. Khi Ready Catalog GLASS, đối chiếu ảnh được giữ, mesh không được giữ/đặt.
4. Bấm 2, đối chiếu generation mới và Ready Room GLASS.
5. Bấm 4, đối chiếu bộ PAPER hiện hành, không còn code GLASS trong snapshot.
6. Bấm X, kiểm tra false và bộ PAPER vẫn được giữ.
7. Bấm C, kiểm tra Idle, ID/bundle/code/title rỗng, các cờ held và display đều false.
8. Bấm C lần nữa, kiểm tra vẫn Idle và không xuất hiện nội dung cũ trở lại.

Từ generation ban đầu 0, nếu không có lệnh khác, ba Request hợp lệ cấp 1, 2, 3; X không tăng; hai Clear cấp 4, 5. Không dùng đúng các số ấy cho ca đã bấm thêm Request trước đó.

## 10. Ma trận nghiệm thu theo từng cổng

Các ca độc lập phải dùng phiên mới hoặc setup đầu ca được ghi rõ. Không lấy generation của vòng baseline rồi đối chiếu với oracle “từ 0” của ca độc lập.

| Mã | Setup và thao tác | Kết quả kỳ vọng cần thu |
| --- | --- | --- |
| A01 | Hai ID scan đúng, chưa có primary load, một quầy | Idle, operational, owner; path list có hai định nghĩa |
| A02 | Từ Idle gọi GLASS Catalog | Request=true; cuối Ready/Catalog, code GLASS, definition/image held, mesh/display false |
| A03 | Từ Idle gọi GLASS Room | Cuối Ready/Room, code GLASS, definition/mesh/display true, image held false |
| A04 | Ready GLASS Room → PAPER Room | Generation tăng, cuối PAPER; không dùng snapshot GLASS làm view hiện hành |
| A05 | Ready PAPER rồi gửi DA_Unknown | false; generation, ID và view PAPER giữ nguyên |
| A06 | Clear sau Ready Room | Idle; ID, bundle và display rỗng, ba held false |
| A07 | Clear lần hai | Vẫn Idle, không tạo load; generation có thể tăng |
| A08 | Gửi cùng ID/use hợp lệ hai lần | Hai generation mới; lần sau là yêu cầu mới theo hợp đồng, không cache-hit bất biến |
| A09 | Yêu cầu GLASS rồi PAPER khi GLASS thực sự còn chờ | Chỉ yêu cầu hiện hành được Ready; callback GLASS nếu tới không đổi PAPER |
| A10 | Yêu cầu rồi Clear khi thực sự đang Loading | Idle giữ nguyên khi kết quả cũ có thể tới; không dựng lại tên/mesh |
| A11 | Definition có Title rỗng trong ca riêng | Request được nhận, callback Failed/INVALID_DEFINITION; không giữ nửa bộ |
| A12 | Code của DA_Glass sửa thành PAPER | Failed/EXHIBIT_CODE_MISMATCH; không công bố thành công chỉ vì mesh hợp lệ |
| A13 | Catalog metadata sai tên nhóm, đích chưa resident | Có thể thất bại CATALOG_IMAGE_NOT_RESOLVED; giữ bằng chứng path/bundle, không tải đồng bộ để cứu |
| A14 | Không bật checkbox ownership | Startup Failed, operational=false; không tự unload trạng thái có trước |
| A15 | Quầy thứ hai cùng process | Một chủ được nhận, chủ còn lại Failed; không coi cả hai cùng hoạt động là đạt |
| A16 | ID ngoài scan hoặc sai loại entry | Startup Failed; chưa có ca tải gameplay hợp lệ |
| A17 | EndPlay trong lúc có nội dung hoặc load | Bỏ quyền dùng/quyền owner; không truy cập object quầy cũ để in snapshot |
| A18 | Output packaged mới với đúng rules | Hai ID khám phá được, Catalog/Room thực sự resolve trong output đó |

A13 cần đích chưa resident: ảnh đã mở trong Editor có thể che metadata sai. Khi không đủ điều kiện, ghi chưa thử thay vì báo bundle đúng.

A09/A10 cần giao thoa thật. Hoàn tất quá nhanh thì chưa thử; không Sleep trên game thread. Harness generation riêng không thay bằng chứng I/O engine.

### 10.1. Phiếu chứng cứ chưa chạy

```json
{
  "caseId": "A03",
  "enginePatchBuild": null,
  "targetConfiguration": null,
  "launchMode": "Standalone",
  "map": "L_GalleryPackLab",
  "input": {
    "assetName": "DA_Glass",
    "use": "Room"
  },
  "expected": {
    "phase": "Ready",
    "code": "GLASS",
    "definitionHeld": true,
    "imageHeld": false,
    "meshHeld": true,
    "displayHasMesh": true
  },
  "evidence": {
    "nativeBuild": "NOT RUN",
    "scanConfiguration": "NOT RUN",
    "runtime": "NOT RUN",
    "observedSnapshot": null
  }
}
```

null là chưa có quan sát, không phải code rỗng đã được xác nhận. Nếu build lỗi, lưu lỗi đó; runtime vẫn NOT RUN. Không dùng ảnh của binary trước lần sửa source để điền phiếu của source mới.

### 10.2. Cổng chứng cứ của đúng bộ nội dung

Hồ sơ phải gắn engine patch/build, target/configuration, process/launch mode, map, class quầy, paths và rules của cùng phiên. Lưu trace có generation/ID/use; không dùng ảnh từ binary cũ hoặc từ asset chưa lưu để nhận source mới đạt. Bảy cổng dưới đây hiện đều **NOT RUN**.

| Cổng | Bằng chứng phải giữ khi thực hành | Hiện có |
| --- | --- | --- |
| Tích hợp native | UHT/compiler của bốn tệp, macro/dependency thực và binary tương ứng | NOT RUN |
| Đăng ký nội dung | Hai instance đúng lớp; path list, type/name và entry scan khớp; chưa gọi load để che thiếu scan | NOT RUN |
| Nhu cầu Catalog/Room | A02/A03 từ setup độc lập; definition hợp lệ và đúng đích nhóm đã resolve, các cờ/view được đọc riêng | NOT RUN |
| Thay thế và từ chối | Baseline A04/A05 cùng A11/A12 ở ca riêng; ghi bool/error, phase và nội dung trước/sau | NOT RUN |
| Callback và generation | A09/A10 thực sự có khoảng chờ/giao thoa; ghi thứ tự request/clear/completion, không chỉ ảnh cuối | NOT RUN |
| Ownership và teardown | A14/A15/A17, phần do quầy dọn và trạng thái các chủ khác; không dereference instance cũ | NOT RUN |
| Phân phối | Cook/stage/package của output mới, nền tảng và A18 trong chính executable đó | NOT RUN |

Build lỗi thì dừng trước runtime, giữ lỗi đầu tiên. Startup Failed là chưa tạo ca tải gameplay hợp lệ, không là kết luận Catalog hay Room hỏng. A13 chưa có điều kiện đích chưa resident thì chưa thử metadata; A09/A10 tải quá nhanh thì chưa thử giao thoa. Không chèn Sleep, phát callback giả hay tăng số request để biến điều kiện chưa có thành bằng chứng của engine.

Một harness riêng có thể kiểm tra logic generation nhưng phải được ghi đúng mức; fixture hiện không cung cấp harness ấy. Khi một oracle lệch, giữ bước lệch đầu với snapshot thực trước khi Clear, vì Clear sẽ thay đổi chính trạng thái đang điều tra. Chỉ nhận cổng đã có chứng cứ, không suy A03 Ready thành cook đạt, không suy ba cờ false thành RAM đã giảm hoặc không còn holder ngoài quầy.

## 11. Cook, chunk và bản phân phối là cổng riêng

Scan trả lời “manager biết ID nào”, không thay việc chuẩn bị nội dung cho nền tảng. Chạy Editor không nghiệm thu output đóng gói. [Content Cooking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-in-unreal-engine?application_version=5.6)

Ca cơ sở dùng Always Cook và chunk 0 để giảm biến số. Lưu asset/config, kiểm tra không Editor Only/excluded, tạo output mới bằng workflow của engine/platform, giữ log cook/stage/package rồi chạy chính executable ấy. Thu lại A01/A02/A03/A06/A18 cùng nền tảng và cấu hình; không bấm PIE rồi ghi packaged.

Khi thiếu asset, giữ ID/soft path/lỗi thực và sửa nguồn rule hoặc dependency có bằng chứng. Không thêm mọi Content vào cook chỉ để che việc chưa hiểu nguyên nhân. Bài không triển khai tải DLC, mount chunk hoặc một chuỗi lệnh cook dùng chung mọi SDK.

RoomMesh có material giữ ảnh Catalog thì ảnh đó vẫn có thể resident khi chỉ yêu cầu Room. Audit reference để xác định đường kéo và kiểm tra lại output sau khi tách nội dung; không suy độc lập vật lý toàn bộ dependency từ hai bundle của schema.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa trong ca |
| --- | --- | --- |
| Có file nhưng ID không đăng ký | Sai type, base class, path hoặc asset chưa lưu; gameplay không có ánh xạ | Đối chiếu từng ô scan với GetPrimaryAssetId và path thực trước khi tải |
| Chọn Blueprint class thay Data Asset instance | Sai cách lưu primary type; lookup/cast không còn đúng hợp đồng | Tạo instance của native class, giữ Has Blueprint Classes=false |
| Gắn hard reference của tất cả bộ lên level | Nội dung bị kéo sớm, phép thử on-demand không còn có nghĩa | Giữ ID/metadata nhẹ, audit các tham chiếu ngoài quầy |
| Gõ AssetBundles=Rooms thay Room | Tên nhóm không khớp yêu cầu; đích có thể không được tải | Sửa metadata, build/lưu lại asset và kiểm tra bundle data của đúng bản |
| Get trả null rồi gọi LoadSynchronous trong callback | Che lỗi nhóm/cook bằng đường tải khác, có thể chặn game thread | Giữ Failed rõ ràng và sửa nguồn cấu hình có bằng chứng |
| Gán Loading sau lời gọi load | Callback sớm đã Ready bị ghi đè | Ghi ticket và state trước, không ghi lại sau API |
| Handle trả rỗng bị nhận là thất bại | Không phân biệt trường hợp không còn việc tải với lỗi nội dung | Dùng callback và validation object; không dùng riêng pointer handle làm oracle |
| Callback cũ unload ID của nó | Yêu cầu mới có thể đang dùng lại cùng ID | Callback hết quyền chỉ bỏ qua; coordinator hiện hành chịu trách nhiệm dọn |
| Hai quầy cùng unload một primary ID | Quyền quản lý global bị tưởng là riêng từng consumer | Giữ fixture một chủ; sản phẩm nhiều consumer cần broker/lease thật |
| Reset field mesh nhưng component còn giữ | Bỏ sót nơi dùng là cạnh mạnh độc lập | Clear component, property rồi primary load theo hợp đồng |
| Unload xong vẫn thấy asset trong Editor | Có holder hoặc dependency khác, hoặc lịch GC chưa tới | Kiểm kê đường giữ, không kết luận leak chỉ từ một lần IsValid |
| Một lần PIE đạt được báo packaged đạt | Cổng phân phối chưa được chạy | Thu chứng cứ riêng từ output mới trên nền tảng đích |
| Sửa Title trực tiếp như state người xem | Data Asset dùng chung bị sửa thành dữ liệu phiên | Giữ định nghĩa chỉ đọc, state cá nhân đặt ở chủ thể khác |
| Lặp Request mỗi Tick khi chưa Ready | Tự vô hiệu generation và tạo churn, có thể không bao giờ dùng kết quả | Yêu cầu theo sự kiện lựa chọn, chờ/hiện trạng thái bằng đọc snapshot |

## 13. Bài thực hành độc lập

### Bài 1. Ba loại tên

Một tester báo: “GalleryPack:DA_Paper đúng cú pháp nên asset đã có trong bản game”. Họ đưa thêm đường /Game/Gallery/Packs/DA_Paper.DA_Paper nhưng chưa chạy packaged.

Nêu ba cổng còn phải kiểm tra và xác định thông tin nào trong hai chuỗi là type/name, thông tin nào là object path. Không đề xuất tải đồng bộ làm bằng chứng chung.

### Bài 2. Tính generation và snapshot

Từ phiên mới Idle/gen0, gọi GLASS Catalog; giả sử hoàn tất Ready. Gửi DA_Unknown, rồi gọi PAPER Room và giả sử hoàn tất Ready, cuối cùng Clear hai lần.

Cho generation sau từng bước, code hiện hành và các cờ image/mesh/display ở ba mốc Ready GLASS, Ready PAPER và sau Clear. Giữ riêng bool từ chối và kết quả của callback.

### Bài 3. Callback cũ dùng lại cùng ID

Yêu cầu A là DA_Glass/Catalog/gen7. Sau đó người xem gửi B là DA_Glass/Room/gen8. Callback A tới khi B còn Loading.

Vì sao chỉ so ID là thiếu? Vì sao callback A không nên tự UnloadPrimaryAsset(DA_Glass)? Nêu các cổng đủ để A không được commit.

### Bài 4. Bộ trưng bày không độc lập như tưởng

RoomMesh của PAPER dùng một material có hard reference tới T_PaperCatalog. Quầy Ready Room có bCatalogImageHeld=false, nhưng một công cụ quan sát thấy texture đó resident.

Đây đã là bằng chứng leak chưa? Cần vẽ những đường nào? Nếu mục tiêu là Room không kéo ảnh danh mục, sửa hợp đồng hoặc nội dung ở đâu, và ca kiểm chứng mới cần gì?

### Bài 5. Hai view cần cùng bộ

Hai tab A/B dùng cùng GalleryPack:DA_Glass. A đóng nên gọi unload, B vẫn mở. Người sửa đề xuất bLoadedA và bLoadedB để mỗi tab tự dọn.

Giải thích vì sao hai bool không làm API global trở thành reference count. Phác thảo ticket/lease và người quyết định bundle union; không cần viết broker hoàn chỉnh.

### Bài 6. Phân loại chứng cứ

Một báo cáo có: native build thành công; A03 Ready trong PIE; A09 không quan sát được Loading; output packaged cũ thiếu asset; tool tính khoảng 300 MiB resident trước và sau Clear không đổi.

Viết kết luận đúng phạm vi cho từng ý. Chỉ ra điều nào FAIL, điều nào chưa có điều kiện, điều nào không đủ để kết luận giải phóng nội dung của quầy thất bại.

<details>
<summary>Đáp án và gợi ý bài thực hành</summary>

**Bài 1.** Type là GalleryPack, Name là DA_Paper; chuỗi /Game/... là object path. Cần đối chiếu đăng ký/scan, load và validation của bộ/bundle, rồi cook/output packaged đúng nền tảng. Một chuỗi có thật không chứng minh object đã được đăng ký hoặc có trong output. Đường tải khác không thay bằng chứng của workflow cần thử.

**Bài 2.** Request GLASS được nhận cấp gen1; Unknown=false giữ gen1; PAPER được nhận cấp gen2; hai Clear lần lượt gen3 và gen4. Ready GLASS: code GLASS, image=true, mesh=false, display=false. Ready PAPER: code PAPER, image=false, mesh=true, display=true. Sau Clear: code/ID/bundle rỗng, ba cờ ấy false, phase Idle. Request=true là nhận yêu cầu, không thay callback thành công.

**Bài 3.** ID giống nhưng generation và use khác. Callback phải qua operational/ending/owner, Loading, ticket7=gen hiện hành, ID và use. Gen7 khác8 nên A bị bỏ; Catalog cũng khác Room. Unload theo ID của A có thể bỏ primary load B đang dùng, vì API không nhận lease riêng của A. Chủ hiện hành dọn khi thay yêu cầu; callback lỗi thời không có quyền “sửa” manager.

**Bài 4.** Chưa. Cần vẽ quầy→component→mesh→material→texture, quầy→property và manager→primary load, cùng holder Editor/view khác. bCatalogImageHeld chỉ phủ property đó. Nếu cần tách thật, tạo material/dependency Room không giữ ảnh Catalog hoặc đổi cách tổ chức nội dung; audit và chạy lại trên output/điều kiện thích hợp. Không suy từ một cờ false ra toàn đồ thị.

**Bài 5.** Cần một chủ chung ánh xạ ID tới các lease còn sống và nhu cầu bundle của từng lease. Bỏ lease A chỉ giảm nhu cầu; chủ chung quyết định đổi bundle hoặc unload khi không còn nhu cầu phù hợp. Tab không trực tiếp unload ID global. Bool cục bộ không ngăn một tab khác hoặc subsystem khác thay state, cũng không xử lý callback của thế hệ cũ.

**Bài 6.** Build đạt cổng native của đúng bản. PIE A03 chỉ đạt ca đó, chưa packaged. A09 chưa đủ điều kiện giao thoa nên chưa thử, không PASS. Output cũ không nhận làm bằng chứng source/config mới; lỗi thiếu trong output ấy vẫn phải ghi đúng bản. Tổng resident 300 MiB không đổi không tự chứng minh quầy còn giữ ID hoặc có leak; cần snapshot dọn, manager state và đường giữ trong phạm vi đã đo.

</details>

## 14. Câu hỏi tự kiểm tra

1. Primary Asset ID hợp lệ có tự chứa đường dẫn package không?
2. Vì sao fixture chọn Data Asset instance và Has Blueprint Classes=false?
3. Catalog/Room là tên bundle hay hai chunk đã được tạo?
4. Request=true có bảo đảm ReadState ngay sau đó phải Loading không?
5. Khi nào callback hoàn tất mà vẫn phải Failed?
6. Vì sao quầy không giữ return handle để duy trì LoadPrimaryAsset?
7. Bỏ qua callback cũ có đồng nghĩa I/O cũ chưa từng xảy ra không?
8. Clear gen đạt MAX_int32 có cần wrap về 0 để vô hiệu callback không?
9. bRoomMeshHeld=false có chứng minh texture dependency đã được GC không?
10. A03 đạt trong Editor đã đủ để đóng hồ sơ phát hành chưa?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Manager cần ánh xạ đăng ký từ type/name tới asset; cú pháp ID không thay scan.
2. Vì schema truy cập object định nghĩa, không load một lớp Blueprint để lấy defaults hoặc spawn instance.
3. Là hai nhóm yêu cầu tải. Chunk/cook/phân phối có cấu hình và chứng cứ riêng.
4. Không. Callback có thể hoàn tất sớm, nên ngay sau đó có thể Ready hoặc Failed; thứ tự state đã được chuẩn bị để chấp nhận điều ấy.
5. Khi primary object sai/thiếu, definition không hợp lệ, code không khớp, đích nhóm chưa resolve hoặc hậu điều kiện view không đạt.
6. Vì dùng lifetime primary load của manager tới unload; điều này không áp cho mọi API trả streamable handle.
7. Không. Nó chỉ ngăn side effect ứng dụng của kết quả hết quyền, không hoàn tác mọi công việc engine đã làm.
8. Không. Phase và ID bị dọn cũng chặn callback; yêu cầu mới bị từ chối, không tái sử dụng ticket bằng wrap.
9. Không. Đó chỉ là một property của quầy; các nơi dùng, dependency, view hoặc công cụ có thể còn giữ.
10. Chưa. Phải thu cổng cook/output/nền tảng và các ca cần thiết riêng; bài hiện chưa có bất kỳ chứng cứ runtime nào.

</details>

## 15. Checklist nghiệm thu

- [ ] Phân biệt được ID type/name, object path và pointer đã resolve.
- [ ] Hai Data Asset là instance đúng lớp, không là Blueprint class có tên giống.
- [ ] Entry scan khớp type/base/path và hai bundle được lưu từ schema hiện hành.
- [ ] Giữ rõ một chủ load/unload GalleryPack; không nhận nhiều consumer từ guard cục bộ.
- [ ] Chuẩn bị quyền commit trước lời gọi có thể callback sớm.
- [ ] Kiểm tra definition và đích được chọn riêng, không thêm synchronous fallback để che lỗi.
- [ ] Ghi bool nhận yêu cầu khác với phase kết quả.
- [ ] Callback cũ không commit và không unload ID mà yêu cầu mới có thể đang dùng.
- [ ] Dọn Display, property mạnh và primary load theo đúng phạm vi.
- [ ] Không hứa GC hoặc RAM giảm trong một số frame cố định.
- [ ] Tách ca scan, functional load, giao thoa và packaged bằng chứng riêng.
- [ ] Mọi ca chưa thực hiện vẫn NOT RUN, không lấy oracle làm observed.
- [ ] Không tự mở rộng fixture thành DLC, mạng hay broker nhiều consumer.

## 16. Tài liệu tham khảo chính thức

Các nguồn Epic sau được dùng để đối chiếu hợp đồng engine, không chứng minh fixture đã build hay chạy. Nhánh API được ghim 5.5, hướng dẫn được ghim 5.6; kiểm tra lại header của bản engine thực trước khi tích hợp.

- [Asset Management — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/asset-management-in-unreal-engine?application_version=5.6): Phân biệt primary/secondary, Data Asset instance, bundle và cấu hình đăng ký/scan.
- [UPrimaryDataAsset — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UPrimaryDataAsset?application_version=5.5): Tra lớp nền, GetPrimaryAssetId và bundle data được cập nhật khi lưu asset.
- [LoadPrimaryAsset — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/LoadPrimaryAsset?application_version=5.5): Tra wrapper tải một primary ID với danh sách bundle và completion delegate.
- [LoadPrimaryAssets — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/LoadPrimaryAssets?application_version=5.5): Tra lifetime tới unload, handle trả về và khả năng callback chạy trước khi hàm trả.
- [GetPrimaryAssetObject — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/GetPrimaryAssetObject/2?application_version=5.5): Tra overload template lấy object của primary ID đã tải, không dùng như lệnh load dự phòng.
- [UnloadPrimaryAssets — API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UAssetManager/UnloadPrimaryAssets?application_version=5.5): Tra việc bỏ primary load và giới hạn khi các chủ thể khác vẫn giữ nội dung.
- [Object Pointers — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): Đối chiếu soft path, property mạnh và weak observer trong đồ thị giữ sống.
- [Content Cooking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-in-unreal-engine?application_version=5.6): Tra cổng chuyển nội dung cho nền tảng; tách kết quả Editor khỏi dữ liệu output.
- [Cooking and Chunking — UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-and-creating-chunks-in-unreal-engine?application_version=5.6): Tra Primary Asset Rules và Chunk ID; không đồng nhất bundle tải với chunk phân phối.

API ghim 5.5 là điểm đối chiếu chữ ký, không chứng nhận build 5.6; kiểm tra header engine thực. GalleryPackLab, code, oracle và bài tập là thiết kế học tập riêng, **chưa được thực thi trong Unreal**.
