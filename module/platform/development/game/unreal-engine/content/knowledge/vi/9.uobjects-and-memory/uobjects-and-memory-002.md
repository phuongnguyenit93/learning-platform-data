# Tạo UObject bằng NewObject và xác định vai trò của Outer

> **Trọng tâm:** Khi tạo một `UObject`, hãy trả lời riêng hai câu: “Object này nằm trong ngữ cảnh nào?” và “Tham chiếu nào giữ nó còn được dùng?”. `Outer` giúp trả lời câu đầu; nó không thay thế thiết kế tham chiếu mạnh cho câu sau. Bài này xây dựng một phiên tham quan triển lãm ảo để quan sát hai quan hệ ấy mà không nhầm kết thúc phiên với thời điểm bộ gom rác thu hồi bộ nhớ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn đúng `NewObject`, `CreateDefaultSubobject` hoặc `SpawnActor` theo loại đối tượng và thời điểm tạo.
2. Viết một factory nhỏ tạo `UObject` lúc chạy, truyền `Outer` có chủ đích và khởi tạo dữ liệu sau khi tạo.
3. Giải thích khác biệt giữa `Outer`, Actor Owner, package, World và tham chiếu mạnh.
4. Giữ object qua `UPROPERTY(Transient) TObjectPtr<T>` ở một đối tượng còn reachable, đồng thời dùng weak pointer chỉ để quan sát.
5. Tách kiểm tra định danh, trạng thái nghiệp vụ có kết quả xác định khỏi quan sát GC không có thời hạn cố định.

Bài thuộc chương **UObject và bộ nhớ**, module Unreal Engine với Blueprint và C++. Ví dụ là trạng thái triển lãm ảo, không triển khai SaveGame, replication hoặc quản lý tài nguyên toàn ứng dụng.

## 1. Chuẩn bị và giới hạn

Bạn cần biết cách khai báo `UCLASS`, `UPROPERTY`, `UFUNCTION`, một `AActor` C++ và cách đặt Actor vào Level. Dùng một project Unreal Engine 5 có module C++ game.

Mã bên dưới dùng module minh họa tên `GalleryLab`, vì thế macro export là `GALLERYLAB_API`. Nếu module của bạn tên khác, thay macro bằng macro được Unreal sinh cho module ấy. Giữ tên header, tên lớp và tên `.generated.h` đồng bộ. Các module phụ thuộc thông dụng cho mã này là `Core`, `CoreUObject` và `Engine`; không cần Niagara, UMG hoặc asset bên ngoài.

**Mức xác minh:** Đây là mã và kịch bản học tập để tích hợp, biên dịch và kiểm tra trong project của bạn. Bài không báo cáo rằng mã đã build, chạy PIE, qua Automation Test hoặc qua kiểm thử đóng gói trên một phiên bản engine cụ thể. Những kết quả phía dưới được ghi rõ là kỳ vọng, không phải log đo được.

Phạm vi ví dụ:

- Tất cả thao tác tạo, sửa trạng thái và đọc UObject diễn ra trên game thread.
- Session là một lớp C++ cụ thể, không chọn lớp tùy ý từ dữ liệu ngoài.
- Mỗi bàn triển lãm chỉ giữ tối đa một session đang mở.
- Không có callback bất đồng bộ, network, SaveGame hoặc thay đổi Outer sau khi tạo.
- Không gọi `AddToRoot`, `MarkAsGarbage`, `ConditionalBeginDestroy` hoặc cưỡng bức GC.
- Bộ nhớ của session do Unreal quản lý; kết thúc nghiệp vụ chỉ đóng phiên và bỏ tham chiếu của bàn.

## 2. Ba quyết định độc lập khi tạo object

### 2.1. Tạo kiểu gì?

`UObject` không chỉ là một khối bộ nhớ C++ có constructor. Nó tham gia hệ thống kiểu, reflection và vòng đời của Unreal. Epic hướng dẫn tạo UObject lúc chạy bằng `NewObject`, còn default subobject của lớp được khai báo trong constructor bằng `CreateDefaultSubobject`. Không dùng `new` hoặc `delete` thông thường cho instance thuộc hệ UObject. [Objects in Unreal Engine](https://dev.epicgames.com/documentation/unreal-engine/objects-in-unreal-engine)

Ba nhu cầu sau trông giống “tạo object” nhưng không cùng cơ chế:

| Nhu cầu | Công cụ | Lý do chọn |
| --- | --- | --- |
| Một phiên ghi nhận các panel đã xem, không có transform | `NewObject<UVisitSession>` | Dữ liệu và hành vi có reflection, được tạo theo yêu cầu lúc chạy |
| Scene root luôn có trên mỗi instance của bàn | `CreateDefaultSubobject<USceneComponent>` trong constructor | Là cấu trúc mặc định của lớp bàn |
| Một bàn mới thực sự tham gia World | `UWorld::SpawnActor<AVisitSessionDesk>` | Cần quy trình Actor trong World, không chỉ cấp phát một UObject |

Không chọn theo tiền tố biến. Hãy hỏi object cần hiện diện trong World, có default cấu trúc lớp hay chỉ là một instance trạng thái.

### 2.2. Nằm trong đâu?

Tham số `Outer` của `NewObject` chỉ định UObject bao chứa instance mới. API có các overload nhận Outer, tên, flags và tùy chọn lớp; header được công bố là `UObject/UObjectGlobals.h`. Nếu không chỉ định tên, engine có thể sinh tên qua cơ chế tên duy nhất. [NewObject API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/NewObject)

Trong ví dụ:

```cpp
UVisitSession* Candidate =
    NewObject<UVisitSession>(this, NAME_None, RF_Transient);
```

Dòng này nằm trong `AVisitSessionDesk`, nên `this` là bàn đang yêu cầu tạo phiên. Sau khi tạo thành công, điều cần kiểm tra là:

```cpp
Candidate->GetOuter() == this
```

Không suy diễn từ dòng đó rằng session đã có Owner kiểu Actor, đã đăng ký vào World hay đã được lưu xuống đĩa.

### 2.3. Ai giữ nó được dùng?

Đặt một property trên bàn:

```cpp
UPROPERTY(Transient)
TObjectPtr<UVisitSession> ActiveSession = nullptr;
```

Rồi gán instance mới vào property đó. Đây là cạnh tham chiếu mà thiết kế dùng để giữ session khi bàn còn trong đồ thị đối tượng được sử dụng. `TObjectPtr` đứng một mình trong biến cục bộ không thay thế property được engine theo dõi; `TWeakObjectPtr` không giữ đích sống. [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine)

Đây là hai đường khác nhau trong thiết kế:

```text
Quan hệ bao chứa / ngữ cảnh:
    Session.GetOuter() -> Desk

Tham chiếu giữ session đang dùng:
    Desk.ActiveSession -> Session

Quan sát không giữ sống:
    Desk.LastReleasedSession --weak--> Session cũ
```

Mũi tên “Outer” đi từ session về bàn. Nó không phải phép gán tự động vào `Desk.ActiveSession`. Không dựa vào việc bàn còn tồn tại để kết luận mọi UObject từng được tạo với Outer là bàn đều còn cần giữ.

## 3. Outer, Owner, package và World không đồng nghĩa

### 3.1. Outer là quan hệ trong cây đối tượng

`GetOuter()` cho biết UObject trực tiếp mà object nằm trong. Không cần và không nên truy cập trực tiếp field nội bộ chứa Outer. [UObjectBase API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBase?application_version=5.8)

Một sơ đồ minh họa, không phải đường dẫn log bắt buộc:

```text
Package của map / môi trường đang chạy
└── Level
    ├── Desk_A
    │   ├── DeskRoot
    │   └── VisitSession được tạo tại Desk_A
    └── Desk_B
        ├── DeskRoot
        └── VisitSession được tạo tại Desk_B
```

Hai session có cùng lớp nhưng hai Outer khác nhau. Khi chẩn đoán, đọc `GetOuter()` để kiểm tra ngữ cảnh và `GetPathName()` để thấy đường dẫn gồm các phần bao chứa cùng tên. Đường dẫn hữu ích cho log hiện tại, không phải khóa bền vững mặc định của dữ liệu game. [GetPathName API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility/GetPathName?lang=en-US)

### 3.2. Actor Owner là một quan hệ gameplay khác

`AActor::GetOwner()` trả về Owner Actor, được dùng chủ yếu trong ngữ cảnh replication. Nó không phải cách đọc Outer của mọi UObject. `UActorComponent::GetOwner()` lại có hợp đồng trả Actor chứa component qua chuỗi Outer. Hai hàm trùng tên không biến một UObject thuần thành Actor hoặc Component. [AActor GetOwner](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/AActor/GetOwner?lang=en-US), [UActorComponent GetOwner](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/GetOwner?application_version=5.5)

Hệ quả cho ví dụ:

- Session kế thừa `UObject`, không có API Owner riêng chỉ vì Outer là bàn.
- Đổi Owner của bàn, nếu gameplay khác có làm việc ấy, không phải lệnh đổi Outer của session.
- Không cast session thành Actor để tìm Owner.
- Không gọi `SetOwner` như một “cách sửa GC”.

### 3.3. Package không phải lời hứa lưu dữ liệu

Package là một khái niệm tổ chức đối tượng và nội dung của engine. Dùng `GetPackage()` để quan sát package gắn với object; tránh dựa vào một chuỗi cố định trong PIE. Trong API hiện hành, `GetOutermost()` được mô tả là cách cũ có hành vi tương ứng với `GetPackage()`. [UObjectBaseUtility API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility)

Trong thiết kế của bài:

- Object mang `RF_Transient` vì phiên tham quan chỉ phục vụ lượt chạy.
- Property giữ session cũng được đánh dấu `Transient`.
- Không có đường đi SaveGame nào được triển khai.
- Việc nhìn thấy một package không chứng minh session đã trở thành asset hoặc đã được lưu.

Muốn lưu tiến độ, hãy thiết kế dữ liệu lưu riêng gồm ID nghiệp vụ và các giá trị cần khôi phục. Đừng lưu một chuỗi đường dẫn runtime rồi mặc định có thể dựng lại đúng cùng instance ở lần mở game sau.

### 3.4. World phải được xác định bằng hợp đồng cụ thể

Một UObject thuần không tự có đầy đủ vòng đời Actor: không tự có transform, không tự nhận `BeginPlay` và không tự tick chỉ vì Outer là Actor. Bài này không override `GetWorld()` trên session và không gọi timer, spawn hoặc tìm player từ session.

Bàn là Actor và kiểm tra World của chính bàn trước khi nhận yêu cầu tạo. Session chỉ xử lý dữ liệu được truyền vào. Đây là lựa chọn thiết kế nhằm tránh ngầm phụ thuộc vào World qua Outer, không phải tuyên bố mọi UObject đều không thể truy cập World.

Nếu sau này một thao tác cần World, trước hết quyết định ai chịu trách nhiệm: để Actor/Subsystem thực hiện thao tác ấy và truyền kết quả vào session thường rõ hơn việc cho session tự đi tìm toàn cục. Không dùng `GWorld` để vá lỗi thiếu ngữ cảnh, nhất là khi editor có nhiều World.

## 4. Vòng đời tạo, giữ và kết thúc phiên

### 4.1. Không biến constructor thành hàm bắt đầu gameplay

Constructor còn liên quan đến default object và quá trình tạo object của engine. Chỉ đặt mặc định cục bộ ở đó; không tìm player, đọc trạng thái Level hoặc bắt đầu phiên theo biến toàn cục.

Bài dùng `Initialize` sau `NewObject`: chỉ bàn được gọi, chỉ thành công một lần. Đây là hợp đồng do ví dụ áp đặt, không phải hàm mà Unreal tự gọi chỉ vì có tên `Initialize`.

### 4.2. Luồng thành công

```mermaid
flowchart TD
    A["Bàn nhận StartSession"] --> B{"World runtime hợp lệ và chưa đóng?"}
    B -- Không --> X["Từ chối, không tạo session"]
    B -- Có --> C{"Chưa có session đang mở?"}
    C -- Không --> X
    C -- Có --> D{"Mã triển lãm và giới hạn hợp lệ?"}
    D -- Không --> X
    D -- Có --> E["NewObject với Outer = bàn"]
    E --> F["Gán vào UPROPERTY ActiveSession"]
    F --> G["Initialize bằng khóa phiên và cấu hình"]
    G --> H{"Khởi tạo thành công?"}
    H -- Không --> I["Bỏ tham chiếu của bàn, trả lỗi"]
    H -- Có --> J["Trả snapshot giá trị"]
    J --> K["Ghi nhận panel bằng đúng khóa phiên"]
    K --> L["CloseSession: đóng nghiệp vụ"]
    L --> M["Lưu weak observation, xóa ActiveSession"]
    M --> N["GC xử lý bộ nhớ theo điều kiện của engine"]
```

Điểm quan trọng là việc công bố một session đang dùng thông qua property diễn ra trước khi trả kết quả ra ngoài. Khởi tạo ở đây chỉ sửa field, không gọi code ngoài hoặc chờ async. Không áp dụng máy móc đoạn nhỏ này vào một factory có callback reentrant mà không xem lại điểm công bố trạng thái.

### 4.3. Reachability không phải đếm số biến C++

GC của UObject phân tích đồ thị tham chiếu từ các đối tượng gốc. Một cụm object chỉ tham chiếu lẫn nhau nhưng không còn đường đi sử dụng từ gốc không mặc nhiên sống mãi. Ngược lại, bỏ một property không có nghĩa mọi nơi khác cũng đã bỏ tham chiếu. [Unreal Object Handling](https://dev.epicgames.com/documentation/unreal-engine/unreal-object-handling-in-unreal-engine)

Vì vậy báo cáo đúng sau `CloseSession` là:

> Bàn đã đóng phiên và không còn giữ session qua `ActiveSession`.

Không báo cáo:

> Session chắc chắn bị thu hồi ngay ở dòng kế tiếp.

Ngay cả nếu thiết kế chỉ dự kiến một nơi giữ mạnh, công cụ debug, Blueprint hoặc phần mở rộng sau này có thể tạo đường tham chiếu khác. Quan sát weak pointer chỉ phản ánh thời điểm quan sát; nó không phải hợp đồng kết thúc nghiệp vụ.

## 5. Sản phẩm mẫu: hai bàn triển lãm độc lập

### 5.1. Yêu cầu và tiêu chí chấp nhận

Tạo hai Actor bàn trong một Level trống. Mỗi bàn mở một phiên cho một khu triển lãm, ghi nhận tối đa một số panel khác nhau rồi đóng phiên.

| Mã | Tiêu chí chấp nhận của thiết kế |
| --- | --- |
| AC1 | Session được tạo qua `NewObject` trong hàm runtime của bàn |
| AC2 | `Session->GetOuter()` trùng đúng bàn tạo session |
| AC3 | Bàn giữ session bằng property mạnh và không trả UObject mutable ra ngoài |
| AC4 | Mã triển lãm rỗng hoặc giới hạn ngoài `1..8` bị từ chối trước khi tạo |
| AC5 | Một bàn không mở chồng phiên thứ hai |
| AC6 | Panel rỗng, panel trùng hoặc vượt giới hạn không thay đổi số panel |
| AC7 | Lệnh ghi nhận phải mang đúng khóa phiên, kể cả sau khi bàn mở lại |
| AC8 | Đóng bàn A không xóa trạng thái phiên ở bàn B |
| AC9 | Sau đóng, bàn không còn active session; weak pointer có thể còn valid |
| AC10 | Không có tên runtime hoặc thời gian GC cụ thể nào được dùng làm điều kiện đúng |

Khóa `FGuid` của phiên là ID nghiệp vụ tạm thời do factory cấp. `FName` mã triển lãm định danh khu trưng bày. Tên UObject do engine sinh là thông tin kỹ thuật thứ ba. Ba giá trị này có mục đích khác nhau.

Để thu nhỏ bề mặt sử dụng sai, session không cung cấp UFUNCTION sửa trạng thái. Chỉ bàn là bạn của lớp C++ và gọi các hàm sửa. Blueprint gọi bàn, nhận snapshot chứa giá trị, không nhận raw UObject của phiên.

### 5.2. Các tệp trong ví dụ

```text
Source/GalleryLab/
├── VisitSession.h
├── VisitSession.cpp
├── VisitSessionDesk.h
├── VisitSessionDesk.cpp
├── VisitSessionScenario.h
└── VisitSessionScenario.cpp
```

### 5.3. VisitSession.h: dữ liệu phản chiếu và đối tượng phiên

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "VisitSession.generated.h"

class AVisitSessionDesk;

USTRUCT(BlueprintType)
struct GALLERYLAB_API FVisitSessionSnapshot
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    FGuid SessionKey;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    FName ExhibitId = NAME_None;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    int32 PanelLimit = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    int32 PanelCount = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Visit")
    bool bOpen = false;
};

UCLASS(BlueprintType)
class GALLERYLAB_API UVisitSession : public UObject
{
    GENERATED_BODY()

public:
    FVisitSessionSnapshot MakeSnapshot() const;

private:
    friend class AVisitSessionDesk;

    bool Initialize(
        const FGuid& InSessionKey,
        FName InExhibitId,
        int32 InPanelLimit);

    bool RecordPanel(FName PanelId, FString& OutError);
    void Close();

    UPROPERTY(Transient)
    FGuid SessionKey;

    UPROPERTY(Transient)
    FName ExhibitId = NAME_None;

    UPROPERTY(Transient)
    int32 PanelLimit = 0;

    UPROPERTY(Transient)
    TArray<FName> SeenPanels;

    UPROPERTY(Transient)
    bool bInitialized = false;

    UPROPERTY(Transient)
    bool bClosed = false;
};
```

`FVisitSessionSnapshot` không chứa UObject pointer. Một snapshot cũ vẫn là bản sao dữ liệu cũ khi bàn đóng hoặc mở phiên khác. Đây là đặc tính cần dùng cho đối chiếu, không phải cơ chế giữ phiên sống.

### 5.4. VisitSession.cpp: khởi tạo một lần và quy tắc trạng thái

```cpp
#include "VisitSession.h"

bool UVisitSession::Initialize(
    const FGuid& InSessionKey,
    FName InExhibitId,
    int32 InPanelLimit)
{
    check(IsInGameThread());

    if (bInitialized
        || !InSessionKey.IsValid()
        || InExhibitId.IsNone()
        || InPanelLimit < 1
        || InPanelLimit > 8)
    {
        return false;
    }

    SessionKey = InSessionKey;
    ExhibitId = InExhibitId;
    PanelLimit = InPanelLimit;
    SeenPanels.Reset();
    bClosed = false;
    bInitialized = true;
    return true;
}

bool UVisitSession::RecordPanel(FName PanelId, FString& OutError)
{
    check(IsInGameThread());
    OutError.Reset();

    if (!bInitialized || bClosed)
    {
        OutError = TEXT("SESSION_NOT_OPEN");
        return false;
    }

    if (PanelId.IsNone())
    {
        OutError = TEXT("EMPTY_PANEL_ID");
        return false;
    }

    if (SeenPanels.Contains(PanelId))
    {
        OutError = TEXT("DUPLICATE_PANEL");
        return false;
    }

    if (SeenPanels.Num() >= PanelLimit)
    {
        OutError = TEXT("PANEL_LIMIT_REACHED");
        return false;
    }

    SeenPanels.Add(PanelId);
    return true;
}

void UVisitSession::Close()
{
    check(IsInGameThread());
    bClosed = true;
}

FVisitSessionSnapshot UVisitSession::MakeSnapshot() const
{
    FVisitSessionSnapshot Result;
    Result.SessionKey = SessionKey;
    Result.ExhibitId = ExhibitId;
    Result.PanelLimit = PanelLimit;
    Result.PanelCount = SeenPanels.Num();
    Result.bOpen = bInitialized && !bClosed;
    return Result;
}
```

`Close` là thao tác nghiệp vụ đơn giản và có thể gọi lặp mà không tăng count hoặc mở lại phiên. Nó không phải lệnh hủy UObject.

### 5.5. VisitSessionDesk.h: nơi chịu trách nhiệm giữ tham chiếu

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VisitSession.h"
#include "VisitSessionDesk.generated.h"

class USceneComponent;

UCLASS()
class GALLERYLAB_API AVisitSessionDesk : public AActor
{
    GENERATED_BODY()

public:
    AVisitSessionDesk();

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool StartSession(
        FName ExhibitId,
        int32 PanelLimit,
        FVisitSessionSnapshot& OutSnapshot,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Visit")
    bool TryRecordPanel(
        const FGuid& SessionKey,
        FName PanelId,
        FVisitSessionSnapshot& OutSnapshot,
        FString& OutError);

    UFUNCTION(BlueprintCallable, Category = "Visit")
    void CloseSession();

    UFUNCTION(BlueprintPure, Category = "Visit")
    bool HasActiveSession() const;

    UFUNCTION(BlueprintPure, Category = "Visit")
    FVisitSessionSnapshot GetSnapshot() const;

    UFUNCTION(BlueprintPure, Category = "Visit|Debug")
    bool HasExpectedOuter() const;

    UFUNCTION(BlueprintPure, Category = "Visit|Debug")
    FString DescribeActiveIdentity() const;

    UFUNCTION(BlueprintPure, Category = "Visit|Debug")
    bool IsLastReleasedObjectValid() const;

protected:
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Visit")
    TObjectPtr<USceneComponent> DeskRoot = nullptr;

    UPROPERTY(Transient)
    TObjectPtr<UVisitSession> ActiveSession = nullptr;

    TWeakObjectPtr<UVisitSession> LastReleasedSession;

    bool bShuttingDown = false;
};
```

Có ba thành viên cần phân biệt:

- `DeskRoot` là default subobject của Actor.
- `ActiveSession` là instance runtime mà bàn hiện giữ.
- `LastReleasedSession` chỉ phục vụ quan sát instance đã bỏ khỏi bàn.

Tên `LastReleasedSession` có nghĩa “phiên gần nhất bàn đã thả tham chiếu active”, không có nghĩa “phiên engine đã giải phóng bộ nhớ”.

### 5.6. VisitSessionDesk.cpp: factory và giải phóng quyền sử dụng

```cpp
#include "VisitSessionDesk.h"

#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "UObject/Package.h"
#include "UObject/UObjectGlobals.h"

AVisitSessionDesk::AVisitSessionDesk()
{
    PrimaryActorTick.bCanEverTick = false;

    DeskRoot =
        CreateDefaultSubobject<USceneComponent>(TEXT("DeskRoot"));

    SetRootComponent(DeskRoot.Get());
}

bool AVisitSessionDesk::StartSession(
    FName ExhibitId,
    int32 PanelLimit,
    FVisitSessionSnapshot& OutSnapshot,
    FString& OutError)
{
    check(IsInGameThread());
    OutSnapshot = FVisitSessionSnapshot();
    OutError.Reset();

    UWorld* World = GetWorld();
    if (bShuttingDown
        || IsTemplate()
        || !IsValid(World)
        || !World->IsGameWorld())
    {
        OutError = TEXT("DESK_NOT_IN_RUNTIME_WORLD");
        return false;
    }

    if (HasActiveSession())
    {
        OutError = TEXT("SESSION_ALREADY_OPEN");
        return false;
    }

    if (ExhibitId.IsNone() || PanelLimit < 1 || PanelLimit > 8)
    {
        OutError = TEXT("INVALID_SESSION_INPUT");
        return false;
    }

    UVisitSession* Candidate =
        NewObject<UVisitSession>(this, NAME_None, RF_Transient);

    if (!IsValid(Candidate))
    {
        OutError = TEXT("SESSION_CREATION_FAILED");
        return false;
    }

    ActiveSession = Candidate;

    const FGuid NewSessionKey = FGuid::NewGuid();
    if (!Candidate->Initialize(
            NewSessionKey,
            ExhibitId,
            PanelLimit))
    {
        ActiveSession = nullptr;
        OutError = TEXT("SESSION_INITIALIZATION_FAILED");
        return false;
    }

    OutSnapshot = Candidate->MakeSnapshot();
    return true;
}

bool AVisitSessionDesk::TryRecordPanel(
    const FGuid& SessionKey,
    FName PanelId,
    FVisitSessionSnapshot& OutSnapshot,
    FString& OutError)
{
    check(IsInGameThread());
    OutSnapshot = FVisitSessionSnapshot();
    OutError.Reset();

    UVisitSession* Session = ActiveSession.Get();
    if (bShuttingDown || !IsValid(Session))
    {
        OutError = TEXT("NO_ACTIVE_SESSION");
        return false;
    }

    if (Session->MakeSnapshot().SessionKey != SessionKey)
    {
        OutError = TEXT("STALE_OR_WRONG_SESSION_KEY");
        return false;
    }

    if (!Session->RecordPanel(PanelId, OutError))
    {
        return false;
    }

    OutSnapshot = Session->MakeSnapshot();
    return true;
}

void AVisitSessionDesk::CloseSession()
{
    check(IsInGameThread());

    if (UVisitSession* Session = ActiveSession.Get())
    {
        if (IsValid(Session))
        {
            Session->Close();
            LastReleasedSession = Session;
        }
    }

    ActiveSession = nullptr;
}

bool AVisitSessionDesk::HasActiveSession() const
{
    return IsValid(ActiveSession.Get());
}

FVisitSessionSnapshot AVisitSessionDesk::GetSnapshot() const
{
    if (const UVisitSession* Session = ActiveSession.Get())
    {
        if (IsValid(Session))
        {
            return Session->MakeSnapshot();
        }
    }

    return FVisitSessionSnapshot();
}

bool AVisitSessionDesk::HasExpectedOuter() const
{
    const UVisitSession* Session = ActiveSession.Get();
    return IsValid(Session) && Session->GetOuter() == this;
}

FString AVisitSessionDesk::DescribeActiveIdentity() const
{
    const UVisitSession* Session = ActiveSession.Get();
    if (!IsValid(Session))
    {
        return TEXT("NO_ACTIVE_SESSION");
    }

    const UObject* Outer = Session->GetOuter();
    const UPackage* Package = Session->GetPackage();

    const FString OuterPath =
        Outer ? Outer->GetPathName() : TEXT("<none>");

    const FString PackagePath =
        Package ? Package->GetPathName() : TEXT("<none>");

    return FString::Printf(
        TEXT("Class=%s | Name=%s | Path=%s | Outer=%s | ")
        TEXT("Package=%s | ExpectedOuter=%s"),
        *Session->GetClass()->GetName(),
        *Session->GetName(),
        *Session->GetPathName(),
        *OuterPath,
        *PackagePath,
        Session->GetOuter() == this ? TEXT("true") : TEXT("false"));
}

bool AVisitSessionDesk::IsLastReleasedObjectValid() const
{
    return LastReleasedSession.IsValid();
}

void AVisitSessionDesk::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bShuttingDown = true;
    CloseSession();
    Super::EndPlay(EndPlayReason);
}
```

#### Đọc đường đi của tham chiếu

`Candidate` dùng ngắn hạn trong lời gọi đồng bộ; `ActiveSession` mới giữ instance sau khi hàm trả về. Snapshot không chứa pointer. Nhánh kiểm tra Candidate không phải lời hứa mọi lỗi cấp phát hoặc sai hợp đồng engine đều trả nullptr an toàn.

Nếu input sai, chưa tạo gì. Nếu Initialize thất bại, bàn bỏ property, không delete. Factory cố ý không cho caller truyền Outer tùy ý: bàn biết ngữ cảnh của nó.

Khóa phiên ngăn một lệnh cũ tác động phiên mới. Object còn `IsValid` không đồng nghĩa lệnh còn áp dụng được. Đây là kiểm tra nghiệp vụ, độc lập với GC.

Khi `TryRecordPanel` trả `false`, `OutSnapshot` vẫn là snapshot mặc định vì hàm đã reset output ngay đầu. Muốn đối chiếu rằng một lệnh bị từ chối không sửa phiên đang giữ, hãy đọc `GetSnapshot()` của bàn; đừng diễn giải count 0 của output lỗi là count thực đã bị xóa.

### 5.7. VisitSessionScenario.h: Actor gọi API hoàn chỉnh

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "VisitSessionScenario.generated.h"

class AVisitSessionDesk;

UCLASS()
class GALLERYLAB_API AVisitSessionScenario : public AActor
{
    GENERATED_BODY()

protected:
    virtual void BeginPlay() override;

private:
    UPROPERTY(EditInstanceOnly, Category = "Visit Scenario")
    TObjectPtr<AVisitSessionDesk> DeskA = nullptr;

    UPROPERTY(EditInstanceOnly, Category = "Visit Scenario")
    TObjectPtr<AVisitSessionDesk> DeskB = nullptr;
};
```

Hai property là tham chiếu tới bàn đã đặt sẵn. Chúng không cấp phát bàn và không thay thế `SpawnActor`. Ví dụ dùng bàn trong Level để tập trung vào việc tạo session.

### 5.8. VisitSessionScenario.cpp: kịch bản đối chiếu có phân loại

```cpp
#include "VisitSessionScenario.h"

#include "VisitSessionDesk.h"

void AVisitSessionScenario::BeginPlay()
{
    Super::BeginPlay();

    if (!IsValid(DeskA.Get())
        || !IsValid(DeskB.Get())
        || DeskA.Get() == DeskB.Get())
    {
        UE_LOG(
            LogTemp,
            Error,
            TEXT("Assign two different valid desks to the scenario."));
        return;
    }

    if (DeskA->HasActiveSession() || DeskB->HasActiveSession())
    {
        UE_LOG(
            LogTemp,
            Error,
            TEXT("Scenario requires both desks to be initially empty."));
        return;
    }

    int32 Failures = 0;

    const auto Expect =
        [&Failures](bool bCondition, const TCHAR* Label)
        {
            if (!bCondition)
            {
                ++Failures;
            }

            UE_LOG(
                LogTemp,
                Display,
                TEXT("[VisitScenario] %s | %s"),
                bCondition ? TEXT("PASS") : TEXT("FAIL"),
                Label);
        };

    FString Error;
    FVisitSessionSnapshot AInitial;
    FVisitSessionSnapshot BInitial;
    FVisitSessionSnapshot Output;

    if (!DeskA->StartSession(
            TEXT("LightGallery"), 2, AInitial, Error))
    {
        UE_LOG(LogTemp, Error, TEXT("Start A failed: %s"), *Error);
        return;
    }

    if (!DeskB->StartSession(
            TEXT("ShapeGallery"), 1, BInitial, Error))
    {
        UE_LOG(LogTemp, Error, TEXT("Start B failed: %s"), *Error);
        DeskA->CloseSession();
        return;
    }

    Expect(DeskA->HasExpectedOuter(), TEXT("A has its expected Outer"));
    Expect(DeskB->HasExpectedOuter(), TEXT("B has its expected Outer"));

    Expect(
        AInitial.SessionKey.IsValid()
        && BInitial.SessionKey.IsValid()
        && AInitial.SessionKey != BInitial.SessionKey,
        TEXT("The two current sessions have different business keys"));

    UE_LOG(
        LogTemp,
        Display,
        TEXT("A identity: %s"),
        *DeskA->DescribeActiveIdentity());

    UE_LOG(
        LogTemp,
        Display,
        TEXT("B identity: %s"),
        *DeskB->DescribeActiveIdentity());

    Expect(
        DeskA->TryRecordPanel(
            AInitial.SessionKey, TEXT("Panel_01"), Output, Error)
        && Output.PanelCount == 1,
        TEXT("First distinct panel is accepted"));

    const bool bDuplicateAccepted =
        DeskA->TryRecordPanel(
            AInitial.SessionKey, TEXT("Panel_01"), Output, Error);

    Expect(
        !bDuplicateAccepted
        && Error == TEXT("DUPLICATE_PANEL")
        && DeskA->GetSnapshot().PanelCount == 1,
        TEXT("Duplicate is rejected without changing count"));

    Expect(
        DeskA->TryRecordPanel(
            AInitial.SessionKey, TEXT("Panel_02"), Output, Error)
        && Output.PanelCount == 2,
        TEXT("Second distinct panel reaches A limit"));

    const bool bOverflowAccepted =
        DeskA->TryRecordPanel(
            AInitial.SessionKey, TEXT("Panel_03"), Output, Error);

    Expect(
        !bOverflowAccepted
        && Error == TEXT("PANEL_LIMIT_REACHED")
        && DeskA->GetSnapshot().PanelCount == 2,
        TEXT("Overflow is rejected without changing count"));

    const bool bWrongDeskAccepted =
        DeskB->TryRecordPanel(
            AInitial.SessionKey, TEXT("Panel_01"), Output, Error);

    Expect(
        !bWrongDeskAccepted
        && Error == TEXT("STALE_OR_WRONG_SESSION_KEY")
        && DeskB->GetSnapshot().PanelCount == 0,
        TEXT("A key cannot mutate the B session"));

    DeskA->CloseSession();

    Expect(
        !DeskA->HasActiveSession(),
        TEXT("A has no active session after close"));

    Expect(
        DeskB->HasActiveSession()
        && DeskB->GetSnapshot().SessionKey == BInitial.SessionKey,
        TEXT("Closing A leaves B current"));

    UE_LOG(
        LogTemp,
        Display,
        TEXT("OBSERVATION ONLY: released A UObject currently valid = %s"),
        DeskA->IsLastReleasedObjectValid()
            ? TEXT("true")
            : TEXT("false"));

    FVisitSessionSnapshot AReopened;
    if (DeskA->StartSession(
            TEXT("LightGallery"), 2, AReopened, Error))
    {
        const bool bStaleAccepted =
            DeskA->TryRecordPanel(
                AInitial.SessionKey, TEXT("Panel_04"), Output, Error);

        Expect(
            AReopened.SessionKey != AInitial.SessionKey
            && !bStaleAccepted
            && Error == TEXT("STALE_OR_WRONG_SESSION_KEY")
            && DeskA->GetSnapshot().PanelCount == 0,
            TEXT("An old key cannot mutate the reopened session"));
    }
    else
    {
        Expect(false, TEXT("A can open a new session after close"));
    }

    DeskA->CloseSession();
    DeskB->CloseSession();

    UE_LOG(
        LogTemp,
        Display,
        TEXT("[VisitScenario] Finished with %d failed expectations."),
        Failures);
}
```

Không biến nhãn `OBSERVATION ONLY` thành `Expect(!IsLastReleasedObjectValid())`. Việc phiên cũ vẫn còn UObject hợp lệ không làm điều kiện “bàn A đã đóng phiên” sai.

Kịch bản không ép thứ tự `BeginPlay` của hai bàn: nó chỉ cần các bàn hợp lệ trong một game World; bản thân bàn không tạo session trong `BeginPlay`. Nếu project bổ sung hệ thống khởi tạo bàn khác, cần đặt điều kiện “bàn sẵn sàng” riêng thay vì dựa vào thứ tự Actor xuất hiện trong Level.

### 5.9. Vì sao chọn thiết kế này và xử lý ngoại lệ ở đâu?

| Quyết định | Lý do và điểm đánh đổi | Cách đối chiếu trong sản phẩm |
| --- | --- | --- |
| Bàn tự truyền `this` làm Outer và tự giữ `ActiveSession` | Caller không thể gắn phiên sang bàn tùy ý; ngữ cảnh bao chứa và quyền giữ được ghi bằng hai thao tác riêng. Đổi nơi đặt factory sau này phải xem lại cả hai, không chỉ đổi Outer. | `HasExpectedOuter()` kiểm tra ngữ cảnh, còn `HasActiveSession()` cùng property thể hiện trạng thái bàn đang giữ. |
| Trả snapshot giá trị, không trả session mutable | Caller chỉ đọc bản sao, không bypass khóa phiên hoặc vô tình thêm holder giữ session. Đổi lại, UI muốn dữ liệu mới phải hỏi lại bàn, không trông chờ snapshot tự cập nhật. | Sau đóng, snapshot lịch sử vẫn có count cũ trong khi `GetSnapshot()` trả giá trị mặc định. |
| Dùng khóa phiên độc lập với ID triển lãm | Hai bàn có thể xem cùng khu và một bàn có thể mở lại cùng khu mà lệnh cũ không sửa lượt mới. Đổi lại, caller phải giữ đúng khóa của lượt hiện hành. | Nhánh gửi khóa A sang B và nhánh gửi khóa A cũ sau mở lại đều phải bị từ chối, dù Outer vẫn đúng. |
| Tách `CloseSession` khỏi GC | Đóng phiên có hậu điều kiện đồng bộ, không phụ thuộc lịch GC hoặc holder ngoài dự kiến. Weak chỉ hỗ trợ quan sát, không phải điều kiện để cho phép mở lượt mới. | A hết active ngay sau đóng và B không đổi; weak của A cũ được ghi riêng, không đưa vào số expectation thất bại. |

**Nhánh ngoại lệ cần giữ khi tích hợp:** Input sai hoặc bàn đang bận bị chặn trước `NewObject`. Nếu `Initialize` trả `false`, code bỏ `ActiveSession` và trả `SESSION_INITIALIZATION_FAILED`, không công bố snapshot thành công và không `delete` Candidate. Việc bỏ property chỉ thu hồi quyền giữ của bàn, không hứa đã thu hồi bộ nhớ; lần mở hợp lệ tiếp theo vẫn phải đi lại đầy đủ precondition. Đây là nhánh được thiết kế trong mã, **chưa có bằng chứng runtime** cho việc đã đi qua nhánh đó.

## 6. Quy trình tích hợp và đối chiếu

### 6.1. Chuẩn bị Level

1. Tạo hoặc dùng project C++ thử nghiệm; điều chỉnh macro module trong các header.
2. Đặt các tệp vào module game và yêu cầu toolchain của Unreal xử lý UHT/build.
3. Nếu có lỗi, xử lý lỗi đầu tiên có liên quan trước; không sửa vòng đời object bằng cách loại bỏ macro reflection.
4. Đặt hai `AVisitSessionDesk` khác nhau và một `AVisitSessionScenario` trong Level.
5. Gán property `DeskA` và `DeskB` trên instance scenario bằng hai bàn vừa đặt.
6. Không gán cùng một Actor cho cả hai ô; không có hệ thống khác mở session trên hai bàn trước scenario.
7. Khi tự chạy thử, đọc Output Log và đối chiếu điều kiện ở phần sau.

### 6.2. Ma trận kỳ vọng xác định

| Thao tác | Giá trị kỳ vọng theo mã | Không được suy ra |
| --- | --- | --- |
| Mở A và B hợp lệ | Mỗi bàn giữ một session, Outer đúng từng bàn | Tên session phải có hậu tố số cụ thể |
| Thêm panel đầu vào A | Count A thành 1 | B có cùng count |
| Thêm trùng panel đầu | Từ chối và count A vẫn 1 | Một object mới đã được tạo |
| Thêm panel thứ hai | Count A thành 2 | Session đã hết hiệu lực |
| Thêm panel thứ ba vào A limit 2 | Từ chối và count A vẫn 2 | Cần hủy UObject để sửa lỗi limit |
| Dùng khóa A gửi B | Từ chối, count B vẫn 0 | Outer kiểm tra thay cho khóa nghiệp vụ |
| Đóng A | A không còn active; B không đổi khóa | UObject A chắc chắn đã biến mất |
| Mở lại A | Có khóa phiên mới, count 0 | Instance cũ phải bị thu hồi trước khi mở mới |
| Gửi khóa A cũ sau mở lại | Từ chối, count mới vẫn 0 | Weak pointer nhất thiết đã invalid |
| Đóng khi không có active | Bàn vẫn ở trạng thái không active | Cần gọi GC hoặc delete |

Kết quả xác định ở đây nghĩa là điều kiện logic được thiết kế để đối chiếu khi các tiền điều kiện đã thỏa mãn. Nó không có nghĩa giá trị GUID, địa chỉ bộ nhớ hoặc chuỗi đường dẫn phải giống ở mọi lần chạy.

### 6.3. Ghi quan sát GC riêng

Tự ghi engine/configuration, thời điểm quan sát, active session có còn hay không, weak valid hay không và đã tìm thấy holder khác chưa. Nếu chưa đo thời điểm thu hồi thì ghi “chưa đo”, không suy ra frame.

Weak còn valid chỉ là quan sát. Không thêm ép GC vào tương tác thông thường để làm log trông đúng. Nghiên cứu GC cần bài kiểm tra riêng, có kiểm soát reference graph, editor và cấu hình.

### 6.4. Hồ sơ nghiệm thu không trộn kỳ vọng với kết quả chạy

Bảng dưới là kế hoạch thu bằng chứng cho sáu tệp mẫu, không phải báo cáo đã kiểm thử. Trước khi chạy, ghi engine version, cấu hình build và project/module đã thay macro; sau mỗi lần chạy, ghi kết quả thực cùng log tương ứng. Không nâng một quan sát weak đơn lẻ thành kết luận không rò rỉ bộ nhớ.

| Cổng kiểm tra | Thao tác và điều kiện đạt | Bằng chứng cần giữ | Trạng thái trong bài |
| --- | --- | --- | --- |
| Biên dịch/UHT | Tích hợp đủ sáu tệp, sửa macro đúng module; toolchain xử lý xong mà không có lỗi liên quan | Phiên bản engine, target/configuration, log build | CHƯA CHẠY |
| Định danh hai bàn | Gán hai bàn khác nhau; cả hai `HasExpectedOuter()` đúng và hai khóa khác nhau | Log scenario và identity của A/B | CHƯA CHẠY |
| Tính toàn vẹn count | Panel mới làm tăng count; panel trùng và vượt limit bị từ chối, `GetSnapshot()` không đổi | Kết quả ba expectation tương ứng | CHƯA CHẠY |
| Ngoại lệ đầu vào | Trên bàn trống, mã rỗng hoặc limit ngoài `1..8` trả `INVALID_SESSION_INPUT`; bàn vẫn không active | Kịch bản bổ sung cùng input, lỗi và trạng thái sau từng yêu cầu | CHƯA CHẠY |
| Khóa cũ và đóng phiên | Khóa A không sửa B; đóng A không đổi B; khóa A cũ không sửa lượt A mới | Log scenario, khóa trước/sau và count hiện hành | CHƯA CHẠY |
| Phân loại GC | Sau đóng ghi active và weak riêng; chấp nhận weak còn valid hoặc invalid như một quan sát | Thời điểm quan sát, trạng thái bàn và giới hạn kết luận | CHƯA CHẠY |

Một hàng chỉ đổi thành “đạt trong môi trường đã ghi” khi có đủ bằng chứng của chính hàng đó. Build thành công không thay cho kiểm tra nghiệp vụ; scenario chạy một lần cũng không xác nhận mọi cấu hình đóng gói hoặc thời điểm GC.

## 7. Đối chiếu công cụ và quyền giữ

- **Actor:** Khi cần sinh thêm bàn runtime, dùng quy trình `UWorld::SpawnActor`, không dùng `NewObject<AVisitSessionDesk>`. Bàn phải tham gia World; session chỉ là trạng thái của một lượt xem. [Spawning Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/spawning-actors-in-unreal-engine)
- **Default subobject:** `DeskRoot` thuộc cấu trúc mặc định của lớp, nên được tạo trong constructor. Session có dữ liệu từng lượt, nên tạo lúc runtime. Tên gọi “subobject” một mình chưa quyết định API. [CreateDefaultSubobject API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/CreateDefaultSubobject?application_version=5.8)
- **Outer mặc định:** Transient package có thể là ngữ cảnh hợp lệ, nhưng không phải kho tự giữ mọi object tạm. Đổi Outer không thay thế thiết kế holder.
- **Shared pointer C++:** Không dùng `MakeShared<UVisitSession>` hoặc một unique pointer có ý định delete đích. UObject dùng mô hình GC riêng. [Smart Pointers](https://dev.epicgames.com/documentation/unreal-engine/smart-pointers-in-unreal-engine)

Nếu chuyển factory lên một hệ thống cấp ứng dụng, hãy xem lại cả Outer, tham chiếu giữ và điều kiện kết thúc phiên, không chỉ thay tham số `this`.

## 8. Định danh: tên, Outer và ID nghiệp vụ

| Câu hỏi | Dữ liệu dùng trong bài |
| --- | --- |
| Instance nào trong lần chạy hiện tại? | Lớp, pointer hợp lệ và object path phục vụ debug |
| Nằm dưới ai? | Equality của `GetOuter()` với bàn |
| Lệnh thuộc lượt nào? | `SessionKey` |
| Thuộc khu triển lãm nào? | `ExhibitId` |
| Dữ liệu tại thời điểm chụp? | Snapshot giá trị |

Tên hoặc đường dẫn runtime không mặc định ổn định qua PIE, rename và các lần mở game. ID khu không phân biệt hai lượt xem cùng khu. Khóa phiên không giữ UObject sống. Snapshot không cập nhật ngược khi phiên thay đổi.

Nếu cần nhãn hiển thị, dùng dữ liệu như `FText` riêng; không rename UObject mỗi lần sửa UI. Đổi Outer của object đang dùng có thể ảnh hưởng giả định về đường dẫn, nên bài không dùng nó để “chuyển quyền giữ”.

Outer đúng nhưng thiếu holder là thiết kế lifetime chưa đủ. Holder đúng nhưng nhận lệnh sai phiên vẫn là lỗi nghiệp vụ.

## 9. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
| --- | --- | --- |
| “Truyền `this` nên không cần lưu” | Nhầm quan hệ bao chứa với cạnh giữ; khi hàm trả về, thiết kế không còn holder được theo dõi cho phiên. | Giữ instance trong `UPROPERTY(Transient) TObjectPtr<UVisitSession>` trên bàn còn reachable; chỉ ra cả dòng tạo lẫn dòng gán property. |
| Pointer dùng được ngay nhưng lỗi về sau | Raw pointer member không phản chiếu không tự giữ đích và không tự trở thành tham chiếu an toàn; độ trễ có thể che lỗi lifetime. | Sửa loại holder theo thời gian sử dụng; chỉ dùng raw pointer ngắn hạn trong hợp đồng đồng bộ, không thêm delay để chữa. |
| Session ở sai bàn nhưng tên có vẻ đúng | Hai object có thể có tên ngắn giống nhau ở ngữ cảnh khác; so tên không chứng minh Outer. | Đối chiếu equality `Session->GetOuter() == this` và ghi `GetPathName()` để chẩn đoán. |
| Tìm Owner trên UObject thuần hoặc gọi `SetOwner` để sửa GC | Trộn quan hệ Actor/Component với Outer; hướng sửa không tạo cạnh giữ cho session và có thể không có API phù hợp. | Dùng `GetOuter()` cho ngữ cảnh, property cho giữ sống; chỉ dùng API Owner trong đúng hợp đồng Actor/Component. |
| Session gọi World/timer thất bại | Giả định Outer là Actor thì UObject tự có World và vòng đời Actor; side effect nhận sai hoặc thiếu ngữ cảnh. | Giữ side effect ở bàn đang kiểm tra World, truyền dữ liệu vào session; nếu đổi thiết kế thì xác định hợp đồng World tường minh. |
| Phiên xuất hiện khi editor tạo default object | Đặt trạng thái lượt chơi trong constructor, bị gọi ngoài bối cảnh gameplay mong muốn. | Constructor chỉ đặt default/subobject; tạo và `Initialize` phiên qua factory runtime đã kiểm tra `IsTemplate()` và World. |
| Tạo bàn bằng `NewObject<AVisitSessionDesk>` | Coi Actor chỉ là một UObject cấp phát được; bỏ qua quy trình tham gia World. | Đặt bàn trong Level hoặc dùng `UWorld::SpawnActor`; giữ `NewObject` cho session không có transform. |
| Lệnh cũ sửa phiên mới | Chỉ kiểm tra `IsValid` hoặc ID khu, không phân biệt lượt xem; tiến độ của lượt mới bị thay đổi sai. | So `SessionKey` trước khi ghi panel; cấp khóa mới mỗi lần mở và kiểm tra `STALE_OR_WRONG_SESSION_KEY`. |
| Đóng A làm B mất dữ liệu | Dùng instance hoặc biến static chung ngoài ý muốn; hai bàn không còn trạng thái độc lập. | Giữ property theo từng instance bàn, tạo riêng từng session và đối chiếu khóa/count B sau khi đóng A. |
| Weak còn valid bị xem là thất bại | Nhầm hiệu lực nghiệp vụ với thời điểm thu hồi; test phụ thuộc lịch GC thay vì hợp đồng đóng. | Assert bàn hết active ngay; ghi weak dưới nhãn observation, không ép GC để làm expectation pass. |
| Bỏ property mà object vẫn còn sống bị kết luận ngay là leak | Chỉ xét một cạnh, bỏ qua holder khác hoặc thời điểm GC; bằng chứng chưa đủ để kết luận. | Rà reference graph kể cả UI/registry, ghi điều đã quan sát và điều chưa đo; không hứa thời hạn thu hồi từ một lần bỏ property. |
| `Transient` bị xem là chống GC hoặc là SaveGame | Nhầm ý định serialization với reachability; vừa có nguy cơ thiếu holder vừa tưởng dữ liệu đã được lưu. | Giữ property đúng cách cho lifetime, thiết kế dữ liệu lưu riêng nếu cần; không lấy package hay transient flag làm bằng chứng đã lưu. |
| UHT báo lỗi generated header hoặc macro module | Include sinh mã không ở cuối, tên file/lớp không đồng bộ hoặc export macro sai module; mã chưa thể được công cụ xử lý đúng. | Giữ generated include cuối các include, so tên file/macro và đọc lỗi đầu tiên liên quan; không bỏ reflection để né lỗi. |
| Muốn `delete` session khi đóng | Áp dụng vòng đời C++ thường cho UObject do engine quản lý; có thể gây hỏng quản lý bộ nhớ. | Đóng nghiệp vụ và bỏ property của bàn, để GC xử lý theo đồ thị; không bọc UObject trong smart pointer có ý định tự delete. |

Đừng mặc định mọi lỗi là GC: lỗi UHT cần đọc chẩn đoán build, count sai cần kiểm tra đầu vào, lệnh cũ cần kiểm tra khóa. Chỉ phân tích reachability khi bằng chứng phù hợp.

## 10. Bài thực hành

Mỗi bài dưới đây có đủ dữ kiện riêng. Có thể làm trên giấy hoặc trong một project thử nghiệm tách biệt; không cần lấy trạng thái của bài trước.

### Bài 1. Chọn công cụ tạo

Một trò chơi bảo tàng có ba yêu cầu:

- Mỗi bàn luôn có một scene root.
- Người chơi bấm bắt đầu để tạo trạng thái lượt xem, không có transform.
- Một màn chơi có thể sinh thêm bàn vật lý trong World lúc runtime.

Hãy gán công cụ tạo cho từng yêu cầu và giải thích tại sao hai công cụ còn lại không phải lựa chọn đúng ở vị trí ấy.

### Bài 2. Hai cạnh không giống nhau

Cho đoạn mã được gọi trên game thread:

```cpp
void AMyDesk::Open()
{
    UMySession* LocalSession = NewObject<UMySession>(this);
    CachedSession = LocalSession;
}
```

Biết `CachedSession` là raw pointer member C++ không đánh dấu reflection và không có holder mạnh nào khác được thiết kế. Hãy:

1. Xác định Outer.
2. Chỉ ra điều gì chưa được bảo đảm khi `Open` kết thúc.
3. Đề xuất khai báo member phù hợp nếu bàn muốn giữ phiên.
4. Giải thích tại sao không nên thay cách sửa bằng `delete` hoặc chờ một thời gian.

Không cần giả định object chắc chắn sẽ bị thu hồi tại một thời điểm cụ thể.

### Bài 3. Tách hiệu lực nghiệp vụ khỏi validity

Bàn A vừa thực hiện `CloseSession`. Ngay sau đó:

```text
HasActiveSession() = false
IsLastReleasedObjectValid() = true
```

Đánh giá ba nhận định:

- R1: Bàn A đã kết thúc phiên theo hợp đồng.
- R2: GC của engine chắc chắn bị lỗi.
- R3: Có thể tiếp tục gửi lệnh panel với khóa cũ vì UObject còn valid.

Viết nhận định đúng/sai và một lý do cho từng nhận định.

### Bài 4. Đối chiếu bảng trạng thái

Một bàn chưa có session. Người dùng mở phiên `ExhibitId = ShapeRoom`, limit `2`. Ký hiệu khóa vừa trả về là `K`.

Thực hiện theo thứ tự:

1. `Record(K, Panel_A)`.
2. `Record(K, Panel_A)`.
3. `Record(K, Panel_B)`.
4. `Record(K, Panel_C)`.
5. Đóng phiên.
6. Gửi lại `Record(K, Panel_D)` trước khi mở phiên mới.

Điền kết quả chấp nhận/từ chối, mã lỗi nếu có và count hiện tại bàn có thể đọc sau từng bước. Phân biệt snapshot mặc định sau đóng với snapshot lịch sử caller đã lưu.

### Bài 5. Outer không phải khóa phiên

Hai bàn A và B đều mở triển lãm `LightRoom` và đều có limit `3`. Khóa của A là `KA`, của B là `KB`, hai khóa khác nhau. Session mỗi bàn có Outer đúng.

Một caller gửi `KA` đến `TryRecordPanel` của B. Hỏi:

1. Kiểm tra Outer có thể vẫn pass ở B không?
2. Yêu cầu phải bị chặn ở đâu?
3. Count của B thay đổi thế nào?
4. Nếu chỉ dùng `ExhibitId` làm khóa, lỗ hổng logic nào xuất hiện?

### Bài 6. Thiết kế dữ liệu lưu

Một yêu cầu mới là khi đóng game phải lưu số panel đã xem trong khu `WaterRoom`. Người viết đề xuất lưu `GetPathName()` của session và ngày mai tìm lại đúng pointer ấy.

Hãy viết một đề xuất thay thế gồm:

- Dữ liệu giá trị nào nên được lưu.
- Khi tải lại tạo đối tượng runtime mới thế nào.
- Giá trị nào phải cấp mới cho phiên runtime.
- Vì sao Outer hoặc package quan sát được không đủ để chứng minh đã lưu.

Không cần viết toàn bộ hệ SaveGame.

### Bài 7. Hoàn thiện kiểm tra đầu vào

Độc lập với scenario trong bài, một bàn chưa có session nhận lần lượt ba yêu cầu mở sau; giữa các yêu cầu bàn không thay đổi trạng thái nếu từ chối:

- `ExhibitId = NAME_None`, limit `2`.
- `ExhibitId = LightRoom`, limit `0`.
- `ExhibitId = LightRoom`, limit `8`.

Nêu kết quả từng yêu cầu. Sau yêu cầu thứ ba, một lệnh mở khác hợp lệ đến ngay nhưng chưa đóng phiên. Lỗi nào phải được trả? Có cần tạo rồi hủy Candidate để kiểm tra không?

### Bài 8. Viết báo cáo có bằng chứng

Bạn tự chạy project và chỉ quan sát được:

```text
ExpectedOuter tại A: true
ExpectedOuter tại B: true
A không còn active sau đóng
B vẫn giữ khóa ban đầu
Weak của phiên A cũ: true
```

Viết một báo cáo ba câu: một câu về định danh/ngữ cảnh, một câu về độc lập nghiệp vụ, một câu nêu giới hạn kết luận GC. Không tự thêm số frame, lượng bộ nhớ hoặc kết quả kiểm thử đóng gói chưa quan sát.

## 11. Câu hỏi tự kiểm tra

1. Đối số `this` trong factory của bàn đang chỉ object nào?
2. Có phép gán nào từ session về `Desk.ActiveSession` tự phát sinh chỉ vì có Outer không?
3. Tại sao property mạnh chỉ có ích trong đồ thị sử dụng khi holder cũng còn reachable?
4. Tại sao snapshot không giữ session sống trong ví dụ?
5. Có thể dùng `CreateDefaultSubobject` như factory cho mỗi lượt mở phiên không?
6. Vì sao Actor mới cần cơ chế spawning của World?
7. Một raw pointer member không phản chiếu khác gì raw pointer ngắn hạn trong lời gọi đồng bộ?
8. `RF_Transient` và `UPROPERTY(Transient)` có thay thế quản lý tham chiếu không?
9. Sau khi đóng phiên, điều kiện nào phải đúng ngay theo logic của bàn?
10. Vì sao weak validity không phải điều kiện phiên còn được phép sửa?
11. Tên engine tự sinh có phải khóa lưu game ổn định không?
12. Tại sao bài không gọi `GetWorld` từ session?

## 12. Đáp án và gợi ý tự đối chiếu

<details>
<summary>Đáp án bài tập 1</summary>

Scene root luôn có là default subobject, tạo bằng `CreateDefaultSubobject` trong constructor của bàn. Lượt xem là UObject runtime, tạo bằng `NewObject` khi người chơi bắt đầu. Bàn vật lý xuất hiện mới trong World cần `SpawnActor`.

Không dùng `NewObject` để bỏ qua vòng đời Actor. Không dùng spawning cho session vì session không phải Actor. Không tạo lại scene root bằng factory phiên, vì nó thuộc cấu trúc mặc định của bàn chứ không phải dữ liệu một lượt tham quan.

</details>

<details>
<summary>Đáp án bài tập 2</summary>

Outer là instance `AMyDesk` đang chạy hàm. Nhưng `CachedSession` như mô tả không phải một cạnh giữ mạnh được reflection theo dõi. Việc biến cục bộ rời scope không tự “chuyển quyền giữ” cho raw pointer member.

Nếu bàn cần giữ phiên, khai báo một property như:

```cpp
UPROPERTY(Transient)
TObjectPtr<UMySession> CachedSession = nullptr;
```

Bàn vẫn phải còn reachable và cần xóa property khi không dùng. `delete` không phải cơ chế hủy UObject. Delay cũng không tạo được cạnh tham chiếu; thay đổi thời gian chỉ có thể che triệu chứng. Không kết luận chính xác lúc GC từ đoạn mã ngắn.

</details>

<details>
<summary>Đáp án bài tập 3</summary>

R1 đúng: bàn không còn active session, đúng hậu điều kiện đóng phiên. R2 sai: weak còn valid không chứng minh lỗi GC, vì đây chưa phải bằng chứng object đã đủ điều kiện và đã được thu hồi. R3 sai: quyền sửa phụ thuộc phiên đang active và đúng khóa, không phụ thuộc việc bộ nhớ cũ còn chưa được thu hồi.

Nếu bàn đã mở lại, khóa cũ vẫn bị từ chối. Nếu chưa mở lại, hàm trả `NO_ACTIVE_SESSION`.

</details>

<details>
<summary>Đáp án bài tập 4</summary>

| Bước | Kết quả | Mã lỗi | Count bàn đọc được |
| --- | --- | --- | --- |
| 1 | Chấp nhận | Rỗng | 1 |
| 2 | Từ chối | `DUPLICATE_PANEL` | 1 |
| 3 | Chấp nhận | Rỗng | 2 |
| 4 | Từ chối | `PANEL_LIMIT_REACHED` | 2 |
| 5 | Đóng | Không áp dụng | Snapshot mặc định: count 0, bOpen false |
| 6 | Từ chối | `NO_ACTIVE_SESSION` | Vẫn là snapshot mặc định |

Sau bước 5 bàn không còn phiên hiện hành. Count 0 của snapshot mặc định không có nghĩa phiên cũ chưa từng ghi nhận hai panel. Caller đã giữ snapshot lịch sử có thể vẫn đọc count 2 trong bản sao ấy; snapshot không cập nhật ngược.

</details>

<details>
<summary>Đáp án bài tập 5</summary>

Kiểm tra Outer ở B vẫn pass vì session thực sự thuộc B. Nhưng `KA` khác khóa hiện hành `KB`, nên `TryRecordPanel` của B trả `STALE_OR_WRONG_SESSION_KEY` trước khi gọi hàm thêm panel. Count B không đổi.

Nếu chỉ dùng `LightRoom` làm khóa, hai phiên cùng khu không được phân biệt. Ngữ cảnh bao chứa đúng không giúp phát hiện một lệnh có ID nghiệp vụ quá thô.

</details>

<details>
<summary>Đáp án bài tập 6</summary>

Có thể lưu ID khu triển lãm, danh sách ID panel đã xem hoặc count theo yêu cầu sản phẩm, cùng version dữ liệu cần thiết. Tải dữ liệu qua hệ lưu được chọn rồi tạo runtime session mới bằng factory với holder và Outer rõ ràng.

Cấp một khóa phiên runtime mới để lệnh cũ không được nhận nhầm. Không lưu địa chỉ bộ nhớ và không coi đường dẫn instance runtime là lời hứa tồn tại qua lần mở game khác. Package và Outer cho biết tổ chức object, không chứng minh một quy trình ghi/đọc SaveGame đã chạy.

Thiết kế thực tế còn cần xác định tiến độ được cộng dồn hay thay thế, các panel bị đổi ID và lỗi đọc dữ liệu; bài này chưa triển khai các quy tắc đó.

</details>

<details>
<summary>Đáp án bài tập 7</summary>

Hai yêu cầu đầu bị từ chối với `INVALID_SESSION_INPUT` và không tạo session. Yêu cầu thứ ba hợp lệ nếu bàn đang trong runtime World và không shutdown, tạo phiên limit 8.

Lệnh mở kế tiếp khi phiên chưa đóng trả `SESSION_ALREADY_OPEN`. Không cần tạo rồi hủy Candidate để kiểm tra đầu vào hoặc trạng thái bận: các điều kiện đó đã biết trước dòng `NewObject`.

</details>

<details>
<summary>Đáp án bài tập 8</summary>

Một báo cáo phù hợp:

> Hai session có Outer đúng với từng bàn tại thời điểm kiểm tra. Sau khi đóng A, A không còn phiên active còn B vẫn giữ khóa ban đầu, phù hợp yêu cầu độc lập giữa hai bàn. Weak của phiên A cũ còn valid trong lần quan sát này; chưa có kết luận về thời điểm thu hồi bộ nhớ hoặc trạng thái mọi tham chiếu khác.

Không thay câu cuối bằng “GC không chạy” hoặc “không có leak”, vì dữ kiện hiện có chưa đủ cho cả hai kết luận ấy.

</details>

<details>
<summary>Gợi ý tự kiểm tra 1–6</summary>

1. `this` là instance bàn đang thực thi factory, không phải lớp, Level hay player.
2. Không. Cạnh property là phép gán do code viết riêng.
3. Nếu không còn đường đi sử dụng tới holder, chỉ một nhóm object giữ lẫn nhau không mặc nhiên thành root.
4. Snapshot chỉ chứa GUID, tên và các giá trị số/bool, không chứa tham chiếu UObject.
5. Không cho vai trò phiên runtime trong bài. Default subobject gắn với cấu trúc mặc định của lớp.
6. Actor cần được đưa vào quy trình quản lý của World, không chỉ tồn tại như bộ nhớ UObject.

</details>

<details>
<summary>Gợi ý tự kiểm tra 7–12</summary>

7. Pointer ngắn hạn dùng ngay trong cùng lời gọi có hợp đồng hẹp; raw member dài hạn không tự được GC xem như cạnh giữ. Phải thiết kế lifetime của holder và target.
8. Không. Hai đánh dấu transient liên quan ý định tạm thời/serialization, không phải lá chắn GC.
9. `HasActiveSession()` phải false sau `CloseSession` trong luồng đồng bộ của ví dụ.
10. Object có thể còn hợp lệ trong bộ nhớ nhưng không còn là phiên hiện hành hoặc đã bị đóng nghiệp vụ.
11. Không mặc định. Đường dẫn và tên runtime có thể khác giữa các môi trường và lần chạy.
12. Session được cố ý giữ là logic dữ liệu; side effect và World context thuộc trách nhiệm của bàn.

</details>

## 13. Checklist nghiệm thu / rà soát

- [ ] Phân loại được Actor, default subobject và UObject runtime trước khi chọn API tạo.
- [ ] Nêu được Outer cụ thể của session mà không dùng từ “owner” mơ hồ.
- [ ] Chỉ ra đúng dòng tạo bằng `NewObject` và dòng gán property giữ mạnh.
- [ ] Phân biệt `DeskRoot`, `ActiveSession` và `LastReleasedSession`.
- [ ] Không tạo phiên gameplay trong constructor hoặc trên default object.
- [ ] Tách `Initialize` một lần khỏi khởi tạo mặc định của engine.
- [ ] Các nhánh dữ liệu sai không làm tăng count hay mở phiên chồng.
- [ ] Khóa phiên cũ không sửa được phiên mới.
- [ ] Snapshot lịch sử không bị nhầm với trạng thái bàn hiện tại.
- [ ] Đóng phiên không dùng `delete` và không hứa thu hồi bộ nhớ tức thì.
- [ ] Báo cáo riêng kỳ vọng logic và quan sát weak/GC.
- [ ] Không coi Outer, transient package hay object path là hệ SaveGame.
- [ ] Đã ghi rõ điều gì thực sự được build/chạy trong môi trường của mình; chưa chạy thì ghi chưa chạy.

## 14. Tài liệu tham khảo

Các liên kết dưới đây là tài liệu Epic. Khi tích hợp, chọn phiên bản tài liệu tương ứng với engine của project, nhất là trang overload và header API.

1. [Objects in Unreal Engine](https://dev.epicgames.com/documentation/unreal-engine/objects-in-unreal-engine): nền tảng UObject và cách tiếp cận khởi tạo.
2. [NewObject API](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/NewObject): overload, Outer, tên, flags và template.
3. [UObjectBase API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBase?application_version=5.8): tra `GetOuter` và thông tin định danh cơ bản.
4. [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine): chọn tham chiếu mạnh, yếu và các kiểu con trỏ UObject.
5. [Unreal Object Handling](https://dev.epicgames.com/documentation/unreal-engine/unreal-object-handling-in-unreal-engine): reflection, tham chiếu và mô hình reachability.
6. [CreateDefaultSubobject API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/CreateDefaultSubobject?application_version=5.8): đối chiếu với cấu trúc mặc định của lớp.
7. [Spawning Actors](https://dev.epicgames.com/documentation/en-us/unreal-engine/spawning-actors-in-unreal-engine): phân biệt việc tạo Actor tham gia World.
8. [GetPathName API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility/GetPathName?lang=en-US): đọc đường dẫn để chẩn đoán.
9. [UObjectBaseUtility API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObjectBaseUtility): tra package và các hàm tiện ích object.
10. [Smart Pointers](https://dev.epicgames.com/documentation/unreal-engine/smart-pointers-in-unreal-engine): hiểu vì sao mô hình shared/unique pointer C++ không thay thế GC của UObject.

**Ý chính cần giữ:** Tạo đúng kiểu object, chọn Outer có ý nghĩa, lưu đúng tham chiếu cần giữ, rồi kết thúc quyền sử dụng bằng quy tắc nghiệp vụ rõ ràng. Việc GC thu hồi bộ nhớ là một lớp trách nhiệm khác, không phải đồng hồ của phiên tham quan.
