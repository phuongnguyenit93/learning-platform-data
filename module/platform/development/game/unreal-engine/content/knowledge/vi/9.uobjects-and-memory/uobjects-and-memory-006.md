# Dùng soft object pointer và soft class pointer cho nội dung tải theo nhu cầu

> **Trọng tâm bài học:** Một lựa chọn nội dung chưa cần trở thành nội dung đang nằm trong bộ nhớ. **Nguyên tắc cốt lõi:** Dùng soft reference để mô tả lựa chọn, nhưng thiết kế riêng quyền yêu cầu tải, quyền áp dụng kết quả và những cạnh giữ nội dung trong lúc sử dụng; đóng quầy phải vô hiệu hóa kết quả cũ mà không xóa nhầm cấu hình cho lần mở sau.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt tham chiếu đến một asset, tham chiếu đến lớp Blueprint và tham chiếu đến một instance đang hoạt động.
2. Chọn soft reference khi nội dung chỉ cần được tải sau một quyết định của người dùng.
3. Thiết kế trạng thái ứng dụng độc lập với trạng thái của soft pointer.
4. Tải một nhóm mesh và lớp cấu hình bằng `FStreamableManager`, kiểm tra từng kết quả và không cập nhật từ yêu cầu đã cũ.
5. Giữ nội dung đã nhận bằng các property được Unreal theo dõi, rồi dọn đúng những cạnh tham chiếu do quầy quản lý.
6. Kiểm chứng riêng tính đúng chức năng, cách đóng gói và tác động hiệu năng, không dùng một lần chạy trong Editor để kết luận cả ba.

## 1. Bối cảnh và phạm vi

**Bối cảnh:** Chương UObject và bộ nhớ của module Unreal Engine với Blueprint và C++. Ví dụ là quầy giới thiệu hiện vật trong một không gian triển lãm ảo, không có giao dịch, tải mã từ mạng hoặc xử lý tệp không tin cậy.

**Mức xác minh:** Mã dưới đây là hiện thực học tập để đưa vào project của bạn. Bài không tuyên bố đã build, chạy PIE, đo bộ nhớ hoặc chạy bản đóng gói. Các bảng kết quả là hợp đồng kỳ vọng; người học phải thu chứng cứ thực tế.

## 2. Vấn đề cần giải quyết

Một bảo tàng ảo có nhiều loại hiện vật và nhiều phong cách bảng chú thích. Khách chỉ mở một quầy để xem một bộ nội dung tại một thời điểm. Nếu lớp quầy giữ trực tiếp toàn bộ mesh và toàn bộ lớp trình bày, việc mở khu vực chung có thể kéo vào những nội dung chưa được chọn.

Ta muốn hai quyết định độc lập:

- **Chọn nội dung:** Quầy biết mesh nào và kiểu chú thích nào nên dùng.
- **Dùng nội dung:** Quầy chủ động gửi yêu cầu khi khách mở xem, chỉ hiển thị sau khi cả hai kết quả hợp lệ.

Khi khách đóng quầy trong lúc đang chờ, một kết quả tải đến muộn không được làm quầy hiện trở lại. Khi khách đổi bộ lựa chọn, kết quả của lựa chọn trước không được ghi đè lựa chọn mới. Khi tải thất bại, quầy phải thể hiện lỗi thay vì đọc một con trỏ rỗng.

Đây là bài toán hợp đồng sử dụng, không chỉ là thay `TObjectPtr` bằng `TSoftObjectPtr`. Kiểu con trỏ không tự quyết định giao diện đang chờ, yêu cầu nào còn hiệu lực hoặc lúc nào một thao tác đóng phải thắng một callback.

### 2.1. Dữ kiện của sản phẩm mẫu

Tạo project C++ có module minh họa `GalleryLab`. Ta xây:

- Một lớp UObject chỉ chứa mặc định trình bày, tên `UExhibitStyle`.
- Hai lớp Blueprint kế thừa lớp ấy: kiểu Chuông và kiểu Vườn.
- Hai mesh đơn giản do người học tự tạo hoặc chọn trong nội dung được phép sử dụng.
- Một Actor `AGalleryAssetStation` có mesh preview và dòng chữ trạng thái.
- Một lựa chọn mesh và một lựa chọn lớp style, đều là soft reference.
- Tối đa một yêu cầu tải đang được quầy quản lý.
- Không lưu trực tiếp các mesh mẫu bằng `ConstructorHelpers` trong constructor quầy.

Hai bộ dùng để đối chiếu:

| Bộ lựa chọn | Mesh minh họa | Lớp style | Caption mặc định |
|---|---|---|---|
| A | Một hình trụ do bạn chuẩn bị | BP_Style_Bell | Chuông gió |
| B | Một khối lập phương do bạn chuẩn bị | BP_Style_Garden | Vườn hình học |

Tên trên là fixture do bài đặt ra, không phải nội dung đã có sẵn trong project của bạn. Không sao chép một đường dẫn ví dụ rồi mặc định asset tương ứng tồn tại.

### 2.2. Giới hạn ca mẫu

Ca này không tải level hoặc DLC, không xây cache dùng chung và không quét catalog. Lớp style chỉ cung cấp mặc định đọc; không chứa trạng thái riêng của khách. Không cưỡng bức GC, không hứa loại bỏ mọi giật hình và không dùng status tài liệu như kết quả kiểm thử Unreal.

## 3. Ba loại đích tham chiếu phải phân biệt

### 3.1. Asset object: một mesh cụ thể

Một mesh có thể được chọn bằng property:

```cpp
UPROPERTY(EditAnywhere, Category="Gallery|Selection")
TSoftObjectPtr<UStaticMesh> MeshToLoad;
```

Ý định là tham chiếu đến một asset thuộc kiểu `UStaticMesh`. Soft pointer mang định danh đường dẫn, không phải lệnh lập tức nạp nội dung và không phải cạnh giữ sống mạnh. Khi cần dùng, chương trình phải có quy trình tải rõ ràng. [Object Pointers](https://dev.epicgames.com/documentation/unreal-engine/object-pointers-in-unreal-engine?lang=en-US)

Với quầy, việc designer chọn mesh A nghĩa là quầy đã có cấu hình cho lần mở kế tiếp. Nó chưa có nghĩa khách đã mở quầy, trạng thái đã Ready hoặc component preview đã nhận mesh.

### 3.2. Blueprint class: một kiểu cấu hình

Lựa chọn lớp style dùng kiểu khác:

```cpp
UPROPERTY(EditAnywhere, Category="Gallery|Selection")
TSoftClassPtr<UExhibitStyle> StyleToLoad;
```

Đích ở đây là lớp tương thích với `UExhibitStyle`, chẳng hạn generated class của Blueprint style. API của `TSoftClassPtr` trả `UClass*` khi resolve; đây không phải một instance style riêng. Cách khai báo cho phép chọn lớp con trong property của Unreal. [TSoftClassPtr, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/UObject/TSoftClassPtr?application_version=5.5)

Trong sản phẩm mẫu, lớp style được dùng như một mẫu mặc định chỉ đọc. Hai quầy có thể cùng đọc caption từ lớp Chuông mà không có hai bản sao dữ liệu mutable riêng.

Nếu nhu cầu đổi thành “mỗi khách có bộ đếm đã xem”, không đặt bộ đếm ấy trên CDO. Bạn cần instance trạng thái hoặc một mô hình dữ liệu khác. Tải lớp và tạo instance là hai công việc khác nhau.

### 3.3. Instance: thứ đang hoạt động trong phiên

Actor quầy là một instance trong World. Mesh preview là component của instance đó. Một asset mesh đã tải không tự trở thành Actor trong Level, và lớp style đã tải không tự tạo object theo nghiệp vụ.

So sánh ba câu:

| Câu nói | Đúng khi nào? | Không hàm ý |
|---|---|---|
| “Quầy chọn mesh A” | Soft reference cấu hình trỏ tới A | A đã tải hoặc đã hiển thị |
| “Quầy đã nhận lớp Chuông” | Kết quả tải lớp hợp lệ | Có instance style mới |
| “Quầy đang hiển thị bộ A” | Callback hiện hành đã áp dụng cả mesh và caption | Tất cả quầy khác dùng cùng phiên trạng thái |

Lỗi thiết kế phổ biến là dùng từ “object” cho cả ba mà không nói object nào. Hãy đặt tên biến theo vai trò: `MeshToLoad`, `LoadedMesh`, `LoadedStyleClass`, `PreviewMesh`.

## 4. Không dùng trạng thái con trỏ thay cho trạng thái ứng dụng

### 4.1. Ba phép kiểm tra có ý nghĩa khác nhau

Bảng sau là cách đọc khi debug, không phải hệ thống trạng thái đầy đủ cho giao diện:

| Phép kiểm tra | Câu hỏi chính | Không được kết luận |
|---|---|---|
| `IsNull()` | Tham chiếu hiện tại có rỗng về định danh không? | Không có lỗi cấu hình ở phần còn lại |
| `IsPending()` | Có đích định danh nhưng chưa resolve thành object sống không? | Một request async đang được quầy thực hiện |
| `IsValid()` | Có thể resolve đến object sống hiện tại không? | Bộ gồm mesh và style đã được áp dụng nguyên vẹn |
| `Get()` | Lấy kết quả đang resolve được là gì? | Hàm này tự tải một asset còn thiếu |

Ví dụ quầy vừa được chọn mesh A nhưng chưa ai mở: soft pointer có thể pending. Quầy vẫn phải là Idle, không phải Loading. Một cửa sổ Editor khác đã mở A thì pointer có thể valid; quầy vẫn chưa nhất thiết Ready.

Đặc biệt, sau khi quầy dọn quyền sử dụng của mình, pointer cấu hình có thể tiếp tục resolve vì nơi khác vẫn giữ asset. Không lấy điều đó làm bằng chứng quầy dọn sai.

### 4.2. Bốn trạng thái của quầy

Ta tự định nghĩa bốn trạng thái nghiệp vụ:

- **Idle:** Chưa có bộ nội dung được quầy chấp nhận để hiển thị.
- **Loading:** Một yêu cầu hiện hành đã được quầy khởi tạo.
- **Ready:** Cả mesh và lớp style hiện hành hợp lệ, việc áp dụng vào preview thành công.
- **Failed:** Lựa chọn thiếu, không tạo được request hoặc kết quả không đáp ứng hợp đồng.

Mỗi lần bắt đầu yêu cầu hoặc dọn quầy, một số thứ tự nội bộ tăng lên. Callback mang theo số của yêu cầu đã tạo nó. Chỉ callback có số bằng số hiện hành mới có quyền thay đổi quầy.

```mermaid
flowchart TD
    A["Người dùng yêu cầu xem"] --> B["Dọn quyền sử dụng cũ và tăng serial"]
    B --> C{"Đủ hai lựa chọn"}
    C -->|Không| D["Failed và thông báo rõ"]
    C -->|Có| E["Chụp hai soft reference"]
    E --> F["Tạo handle đang stalled"]
    F --> G{"Handle hợp lệ"}
    G -->|Không| D
    G -->|Có| H["Loading và bắt đầu request"]
    H --> I["Callback mang serial của request"]
    I --> J{"Serial còn hiện hành"}
    J -->|Không| K["Bỏ qua kết quả cũ"]
    J -->|Có| L{"Mesh và class đều hợp lệ"}
    L -->|Không| D
    L -->|Có| M["Giữ bằng property mạnh"]
    M --> N["Áp dụng mesh và caption"]
    N --> O["Ready rồi release handle"]
    H -->|Đóng khi chờ| P["Đóng quầy hoặc EndPlay"]
    O -->|Đóng sau khi dùng| P
    P --> Q["Tăng serial và hủy handle nếu còn"]
    Q --> R["Bỏ preview và các property đã giữ"]
    R --> S["Idle hoặc kết thúc Actor"]
```

Đây là sơ đồ của hiện thực học tập; hai cạnh từ Loading/Ready sang thao tác đóng biểu diễn sự kiện có thể chen vào, không phải yêu cầu callback phải chạy trước khi đóng. Số serial không thay thế tính hợp lệ của UObject; kiểm tra UObject cũng không thay thế kiểm tra serial. Hai cơ chế bảo vệ hai điều khác nhau.

### 4.3. Tải đồng bộ không phải “Get nhưng mạnh hơn”

`LoadSynchronous` là một lựa chọn có hành vi chặn khi cần tải. Nó có thể phù hợp với một bước chuẩn bị được kiểm soát, nhưng không nên giấu trong Tick, binding giao diện hoặc thao tác cần phản hồi mượt. Epic phân biệt soft reference với bước tải thực tế và cảnh báo tải đồng bộ có thể gây khựng. [Referencing Assets](https://dev.epicgames.com/documentation/unreal-engine/referencing-assets-in-unreal-engine?lang=en-US)

Ca mẫu dùng async để thể hiện việc chờ, hủy và kiểm tra kết quả. Bài không đưa ra cam kết thời gian khung hình, cũng không dùng một khoảng Delay cố định như chứng cứ tải đã xong.

## 5. Hợp đồng của bộ nạp theo nhu cầu

### 5.1. Đầu vào và đầu ra

Đầu vào là một mesh soft reference và một style soft class reference. Cả hai bắt buộc có định danh; không có chế độ “thiếu style thì dùng ngẫu nhiên style đang ở bộ nhớ”.

Đầu ra thành công là:

1. `State == Ready`.
2. `LoadedMesh` giữ mesh đã chấp nhận.
3. `LoadedStyleClass` giữ lớp style đã chấp nhận.
4. Component preview dùng chính mesh ấy.
5. Caption là giá trị đọc từ mặc định lớp style.
6. Handle của request đã được release, nhưng những property cần dùng vẫn còn.

Đầu ra thất bại là Failed với preview rỗng, caption thông báo lỗi và không giữ một nửa bộ mới. Dữ liệu cấu hình vẫn còn để người dùng sửa hoặc thử lại.

### 5.2. Chụp lựa chọn tại thời điểm yêu cầu

Không để callback đọc trực tiếp hai property mà designer hoặc giao diện có thể thay đổi. Trong mã, `PendingMesh` và `PendingStyle` chụp cấu hình khi request bắt đầu.

Ví dụ:

1. Người dùng chọn bộ A.
2. Quầy chụp A và tạo request số 11.
3. Người dùng chọn bộ B; API cấu hình dọn request cũ và làm serial thay đổi.
4. Callback số 11 không còn quyền áp dụng.
5. Chỉ yêu cầu mới cho B có thể làm quầy Ready.

Trong phạm vi bài, mọi thao tác diễn ra trên game thread. Không có mutex và không có việc gọi API quầy từ worker thread riêng.

### 5.3. Vì sao dùng handle đang stalled?

Mẫu tạo handle với `bStartStalled=true`, lưu nó vào field, rồi mới gọi `StartStalledHandle`. Ý định là hoàn tất việc đăng ký ownership của request trước khi bắt đầu tải.

`RequestAsyncLoad` có thể nhận nhóm đường dẫn, delegate, priority và tùy chọn quản lý handle; tham số stalled được API công bố riêng. Dáng gọi trong bài đối chiếu tài liệu UE 5.5. Với bản engine khác, kiểm tra overload trong header cài đặt thay vì tự suy đoán chữ ký. [RequestAsyncLoad](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FStreamableManager/RequestAsyncLoad?application_version=5.5)

Đây không phải một cách “làm async chạy đồng bộ”. Nó chỉ làm thứ tự thiết lập của phía gọi rõ hơn. Khi asset đã có trong bộ nhớ, ứng dụng vẫn không được giả định callback xảy ra theo đúng một độ trễ đoán trước.

### 5.4. Chuyển quyền giữ sau callback

Khi nhận đủ kết quả, ta ghi mesh và lớp vào các property mạnh trước khi release handle. Phần dùng mesh không được phụ thuộc vào việc một biến cục bộ vừa hết scope.

`ReleaseHandle` báo rằng handle không còn cần giữ nội dung cho chủ thể ấy; nếu gọi trước callback hoàn tất thì việc release có thể được trì hoãn tới sau completion. Nó không phải lệnh buộc mọi chủ thể khác bỏ tham chiếu. [ReleaseHandle](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle/ReleaseHandle?application_version=5.5)

Trong mẫu, số người giữ tài nguyên toàn project không được biết trước. Ta chỉ có thể kiểm kê trung thực những cạnh do quầy tạo ra.

## 6. Sản phẩm mẫu: quầy triển lãm tải nội dung theo nhu cầu

Mẫu gồm ba tệp source. Thay `GALLERYLAB_API` bằng macro export của module thật. Các dependency công khai thông dụng của module là `Core`, `CoreUObject`, `Engine`; bổ sung vào cấu hình module của project nếu chưa có, không tạo một module giả thứ hai.

Đặt `.generated.h` sau các include thông thường trong mỗi header có reflection. Không đặt một include mới phía dưới nó. Mã tập trung vào nạp và quyền sử dụng; không cần Tick, plugin tải nội dung hay thư viện bên ngoài.

### 6.1. ExhibitStyle.h

Lớp style là nơi đặt mặc định caption có thể kế thừa bằng Blueprint. Nó không giữ mesh và không chứa trạng thái runtime của quầy.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "ExhibitStyle.generated.h"

UCLASS(BlueprintType, Blueprintable)
class GALLERYLAB_API UExhibitStyle : public UObject
{
    GENERATED_BODY()

public:
    UPROPERTY(EditDefaultsOnly, BlueprintReadOnly, Category="Gallery")
    FText Caption = FText::FromString(TEXT("Hiện vật"));
};
```

Không cần `ExhibitStyle.cpp` cho khai báo tối giản này. Khi tạo Blueprint con, đặt Caption trong Class Defaults và compile/save Blueprint. Việc bạn vừa mở Blueprint để chỉnh sửa có thể làm lớp đã ở trong bộ nhớ Editor; điều đó không vô hiệu hóa bài học nhưng phải được ghi vào điều kiện quan sát.

### 6.2. GalleryAssetStation.h

Các field được chia theo ba nhóm: cấu hình, ảnh chụp request và nội dung đang giữ. Sự chia nhóm này quan trọng hơn việc tất cả đều có tên chứa chữ “asset”.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Templates/SubclassOf.h"
#include "UObject/SoftObjectPtr.h"
#include "ExhibitStyle.h"
#include "GalleryAssetStation.generated.h"

class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UTextRenderComponent;
struct FStreamableHandle;

UENUM(BlueprintType)
enum class EGalleryLoadState : uint8
{
    Idle,
    Loading,
    Ready,
    Failed
};

UCLASS()
class GALLERYLAB_API AGalleryAssetStation : public AActor
{
    GENERATED_BODY()

public:
    AGalleryAssetStation();

    UFUNCTION(BlueprintCallable, Category="Gallery")
    bool ConfigureSelection(
        TSoftObjectPtr<UStaticMesh> NewMesh,
        TSoftClassPtr<UExhibitStyle> NewStyle);

    UFUNCTION(BlueprintCallable, Category="Gallery")
    void RequestSelected();

    UFUNCTION(BlueprintCallable, Category="Gallery")
    void ClearStation();

    UFUNCTION(BlueprintPure, Category="Gallery")
    FString GetStationReport() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    void InvalidateAndClearRuntime();
    void OnAssetsReady(uint64 CompletedSerial);
    void FailCurrent(uint64 ExpectedSerial, const FString& Reason);
    void ReleaseCompletedHandle();

    UPROPERTY(VisibleAnywhere, Category="Gallery|Components")
    TObjectPtr<USceneComponent> StationRoot;

    UPROPERTY(VisibleAnywhere, Category="Gallery|Components")
    TObjectPtr<UStaticMeshComponent> PreviewMesh;

    UPROPERTY(VisibleAnywhere, Category="Gallery|Components")
    TObjectPtr<UTextRenderComponent> CaptionText;

    UPROPERTY(EditAnywhere, BlueprintReadOnly,
        Category="Gallery|Selection",
        meta=(AllowPrivateAccess="true"))
    TSoftObjectPtr<UStaticMesh> MeshToLoad;

    UPROPERTY(EditAnywhere, BlueprintReadOnly,
        Category="Gallery|Selection",
        meta=(AllowPrivateAccess="true"))
    TSoftClassPtr<UExhibitStyle> StyleToLoad;

    UPROPERTY(EditAnywhere, Category="Gallery|Selection")
    bool bLoadOnBeginPlay = false;

    UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly,
        Category="Gallery|Runtime",
        meta=(AllowPrivateAccess="true"))
    EGalleryLoadState State = EGalleryLoadState::Idle;

    UPROPERTY(Transient, VisibleInstanceOnly, BlueprintReadOnly,
        Category="Gallery|Runtime",
        meta=(AllowPrivateAccess="true"))
    FString LastMessage;

    UPROPERTY(Transient)
    TSoftObjectPtr<UStaticMesh> PendingMesh;

    UPROPERTY(Transient)
    TSoftClassPtr<UExhibitStyle> PendingStyle;

    UPROPERTY(Transient)
    TObjectPtr<UStaticMesh> LoadedMesh = nullptr;

    UPROPERTY(Transient)
    TSubclassOf<UExhibitStyle> LoadedStyleClass;

    TSharedPtr<FStreamableHandle> ActiveHandle;
    uint64 CurrentSerial = 0;
    bool bEndingPlay = false;
};
```

`ActiveHandle` là shared pointer tới cấu trúc C++ quản lý request, không phải `UObject`. Không đánh dấu nó bằng `UPROPERTY`. Ngược lại, các property giữ kết quả được đặt trong Actor reflected mà engine có thể truy vết. Đừng thay cả hai loại ownership bằng cùng một loại smart pointer chỉ vì tên đều có chữ “pointer”.

### 6.3. GalleryAssetStation.cpp

```cpp
#include "GalleryAssetStation.h"

#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/TextRenderComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "ExhibitStyle.h"
#include "UObject/Class.h"

AGalleryAssetStation::AGalleryAssetStation()
{
    PrimaryActorTick.bCanEverTick = false;

    StationRoot =
        CreateDefaultSubobject<USceneComponent>(TEXT("StationRoot"));
    SetRootComponent(StationRoot);

    PreviewMesh =
        CreateDefaultSubobject<UStaticMeshComponent>(TEXT("PreviewMesh"));
    PreviewMesh->SetupAttachment(StationRoot);
    PreviewMesh->SetMobility(EComponentMobility::Movable);
    PreviewMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    PreviewMesh->SetHiddenInGame(true);

    CaptionText =
        CreateDefaultSubobject<UTextRenderComponent>(TEXT("CaptionText"));
    CaptionText->SetupAttachment(StationRoot);
    CaptionText->SetRelativeLocation(FVector(0.0, 0.0, 120.0));
    CaptionText->SetHorizontalAlignment(EHTA_Center);
    CaptionText->SetWorldSize(24.0f);
    CaptionText->SetText(FText::GetEmpty());
}

void AGalleryAssetStation::BeginPlay()
{
    Super::BeginPlay();

    ClearStation();

    if (bLoadOnBeginPlay)
    {
        RequestSelected();
    }
}

bool AGalleryAssetStation::ConfigureSelection(
    TSoftObjectPtr<UStaticMesh> NewMesh,
    TSoftClassPtr<UExhibitStyle> NewStyle)
{
    if (bEndingPlay)
    {
        return false;
    }

    ClearStation();
    MeshToLoad = NewMesh;
    StyleToLoad = NewStyle;
    LastMessage = TEXT("Đã đổi lựa chọn; chưa yêu cầu tải.");
    return true;
}

void AGalleryAssetStation::RequestSelected()
{
    if (bEndingPlay)
    {
        return;
    }

    InvalidateAndClearRuntime();
    const uint64 RequestSerial = CurrentSerial;

    PendingMesh = MeshToLoad;
    PendingStyle = StyleToLoad;

    if (PendingMesh.IsNull() || PendingStyle.IsNull())
    {
        FailCurrent(
            RequestSerial,
            TEXT("Cần chọn cả mesh và lớp style trước khi tải."));
        return;
    }

    const FSoftObjectPath MeshPath = PendingMesh.ToSoftObjectPath();
    const FSoftObjectPath StylePath = PendingStyle.ToSoftObjectPath();

    if (!MeshPath.IsValid() || !StylePath.IsValid())
    {
        FailCurrent(
            RequestSerial,
            TEXT("Định danh lựa chọn không có dạng đường dẫn hợp lệ."));
        return;
    }

    TArray<FSoftObjectPath> Paths;
    Paths.AddUnique(MeshPath);
    Paths.AddUnique(StylePath);

    State = EGalleryLoadState::Loading;
    LastMessage = TEXT("Đang chờ bộ nội dung hiện hành.");
    CaptionText->SetText(FText::FromString(TEXT("Đang tải...")));

    FStreamableManager& Streamable =
        UAssetManager::GetStreamableManager();

    ActiveHandle = Streamable.RequestAsyncLoad(
        Paths,
        FStreamableDelegate::CreateUObject(
            this,
            &AGalleryAssetStation::OnAssetsReady,
            RequestSerial),
        FStreamableManager::DefaultAsyncLoadPriority,
        false,
        true,
        TEXT("GalleryStation_SelectedBundle"));

    if (!ActiveHandle.IsValid())
    {
        FailCurrent(
            RequestSerial,
            TEXT("Không tạo được handle cho bộ nội dung."));
        return;
    }

    // Giữ một shared pointer cục bộ trong lời gọi bắt đầu.
    const TSharedPtr<FStreamableHandle> HandleToStart = ActiveHandle;
    HandleToStart->StartStalledHandle();
}

void AGalleryAssetStation::OnAssetsReady(uint64 CompletedSerial)
{
    if (bEndingPlay || CompletedSerial != CurrentSerial)
    {
        return;
    }

    if (State != EGalleryLoadState::Loading)
    {
        return;
    }

    UStaticMesh* Mesh = PendingMesh.Get();
    UClass* StyleClass = PendingStyle.Get();

    if (!IsValid(Mesh) || !IsValid(StyleClass))
    {
        FailCurrent(
            CompletedSerial,
            TEXT("Request hoàn tất nhưng thiếu mesh hoặc lớp style."));
        return;
    }

    if (!StyleClass->IsChildOf(UExhibitStyle::StaticClass())
        || StyleClass->HasAnyClassFlags(
            CLASS_Abstract | CLASS_Deprecated | CLASS_NewerVersionExists))
    {
        FailCurrent(
            CompletedSerial,
            TEXT("Lớp style không đáp ứng hợp đồng của quầy."));
        return;
    }

    const UExhibitStyle* Defaults =
        StyleClass->GetDefaultObject<UExhibitStyle>();

    if (!IsValid(Defaults) || Defaults->Caption.IsEmpty())
    {
        FailCurrent(
            CompletedSerial,
            TEXT("Lớp style cần có Caption mặc định không rỗng."));
        return;
    }

    // Chuyển sang những cạnh giữ do Actor sở hữu trước khi release handle.
    LoadedMesh = Mesh;
    LoadedStyleClass = StyleClass;

    if (!PreviewMesh->SetStaticMesh(LoadedMesh.Get()))
    {
        FailCurrent(
            CompletedSerial,
            TEXT("Không áp dụng được mesh lên component preview."));
        return;
    }

    CaptionText->SetText(Defaults->Caption);
    PreviewMesh->SetHiddenInGame(false);

    State = EGalleryLoadState::Ready;
    LastMessage = TEXT("Đã nhận và áp dụng đủ mesh cùng lớp style.");

    PendingMesh.Reset();
    PendingStyle.Reset();
    ReleaseCompletedHandle();
}

void AGalleryAssetStation::FailCurrent(
    uint64 ExpectedSerial,
    const FString& Reason)
{
    if (bEndingPlay || ExpectedSerial != CurrentSerial)
    {
        return;
    }

    InvalidateAndClearRuntime();
    State = EGalleryLoadState::Failed;
    LastMessage = Reason;
    CaptionText->SetText(
        FText::FromString(TEXT("Không tải được nội dung")));
}

void AGalleryAssetStation::ReleaseCompletedHandle()
{
    TSharedPtr<FStreamableHandle> FinishedHandle =
        MoveTemp(ActiveHandle);

    if (FinishedHandle.IsValid())
    {
        FinishedHandle->ReleaseHandle();
    }
}

void AGalleryAssetStation::InvalidateAndClearRuntime()
{
    // Đổi thế hệ trước khi hủy để vô hiệu hóa kết quả cũ về mặt nghiệp vụ.
    ++CurrentSerial;

    if (ActiveHandle.IsValid())
    {
        ActiveHandle->CancelHandle();
        ActiveHandle.Reset();
    }

    PendingMesh.Reset();
    PendingStyle.Reset();

    if (PreviewMesh)
    {
        PreviewMesh->SetHiddenInGame(true);
        PreviewMesh->SetStaticMesh(nullptr);
    }

    if (CaptionText)
    {
        CaptionText->SetText(FText::GetEmpty());
    }

    LoadedMesh = nullptr;
    LoadedStyleClass = nullptr;
    State = EGalleryLoadState::Idle;
}

void AGalleryAssetStation::ClearStation()
{
    InvalidateAndClearRuntime();
    LastMessage = TEXT("Quầy đã dọn quyền sử dụng nội dung.");
}

FString AGalleryAssetStation::GetStationReport() const
{
    const UEnum* StateEnum = StaticEnum<EGalleryLoadState>();
    const FString StateName = StateEnum
        ? StateEnum->GetNameStringByValue(static_cast<int64>(State))
        : TEXT("Unknown");

    return FString::Printf(
        TEXT("State=%s | Serial=%llu | Mesh=%s | Class=%s | %s"),
        *StateName,
        static_cast<unsigned long long>(CurrentSerial),
        *GetNameSafe(LoadedMesh.Get()),
        *GetNameSafe(LoadedStyleClass.Get()),
        *LastMessage);
}

void AGalleryAssetStation::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bEndingPlay = true;
    InvalidateAndClearRuntime();
    Super::EndPlay(EndPlayReason);
}
```

### 6.4. Đọc mã theo quyền sở hữu

Hai field cấu hình được chụp vào Pending trước khi tạo request. Khi callback hợp lệ, kết quả chuyển sang LoadedMesh và LoadedStyleClass, rồi preview nhận mesh và caption. Handle được release sau bước chuyển quyền giữ. Không tách release và gán property mạnh thành hai bước bất đồng bộ; một biến cục bộ không thay cho ownership dài hạn.

### 6.5. Vì sao chọn thiết kế này?

Bộ sản phẩm đầu-cuối là ba tệp ở mục 6.1–6.3, hai bộ asset do người học chuẩn bị ở mục 2.1 và đường gọi kiểm thử ở mục 7.2. Với A hợp lệ, đầu ra kỳ vọng là mesh hình trụ và caption Chuông gió trong trạng thái Ready; đó là oracle của ca F02, không phải ảnh hay log đã thu được.

| Lựa chọn | Lý do trong quầy mẫu | Đánh đổi phải giữ rõ |
|---|---|---|
| Soft object cho mesh, soft class cho style | Một đích là asset dùng trực tiếp, đích kia là lớp để đọc mặc định; picker và kiểu trả về thể hiện đúng hai hợp đồng | Không lấy asset Blueprint rồi coi nó là instance style hoặc lớp đã tải |
| Snapshot lựa chọn và serial cho mỗi request | Callback dùng đúng dữ kiện đã yêu cầu, đồng thời bị chặn nếu lượt xem đã thay đổi | Muốn nhiều request đồng thời cần ownership riêng cho từng request, không dùng chung một ActiveHandle |
| Lưu handle trước khi bắt đầu tải stalled | Field quản lý đã được thiết lập trước khi request hoạt động; mã có một nơi chịu trách nhiệm hủy | Bỏ lời gọi StartStalledHandle khiến quy trình không bắt đầu; đây không phải một bộ giới hạn hiệu năng |
| Chuyển sang property mạnh rồi mới release | Giai đoạn dùng có nguồn giữ rõ ràng, không phụ thuộc sự tồn tại tình cờ của asset editor | Clear phải rà cả component và các property Loaded, không chỉ bỏ handle |
| Đọc CDO mà không sửa CDO | Hai quầy có thể dùng chung mẫu trình bày, còn caption hiển thị được sao chép theo giá trị | Trạng thái riêng của từng khách cần mô hình khác; không ghi ngược vào mặc định dùng chung |

**Nhánh ngoại lệ:** F03 thiếu style bị từ chối trước khi có request; F04 có lớp nhưng Caption rỗng thất bại trong callback hiện hành. Cả hai phải dọn preview và kết quả đang giữ, song không được diễn giải hai ca thành cùng một lỗi tải đĩa. Nếu không tạo được handle hoặc SetStaticMesh từ chối, FailCurrent cũng trả quầy về Failed theo cùng hợp đồng “không giữ nửa bộ”. Những nhánh ấy được nhận diện trong code, chưa có chứng cứ đã được kích hoạt trong Unreal.

### 6.6. Quy tắc “không giữ nửa bộ”

Nếu mesh tải được nhưng style không đáp ứng hợp đồng, quầy không dùng style cũ để vá bộ mới. Nó dọn preview cùng kết quả, chuyển Failed và giữ lựa chọn cấu hình để sửa hoặc thử lại. Sản phẩm cần fallback phải định nghĩa và kiểm thử fallback riêng.

### 6.7. Delegate hợp lệ chưa đủ để callback được phép áp dụng

`CreateUObject` gắn delegate với một UObject thay vì giữ một lambda raw capture `this` không có ràng buộc vòng đời. Phần ràng buộc UObject và cách bind payload thuộc hệ delegate của Unreal. [Delegates](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine)

Nhưng Actor còn tồn tại không có nghĩa yêu cầu của nó còn đúng. Quầy có thể vừa được đóng hoặc đổi sang một lựa chọn khác. Vì vậy callback vẫn phải kiểm tra `bEndingPlay`, serial và trạng thái Loading.

Số serial là mã thế hệ nội bộ, không phải ID tài nguyên, khóa mạng hay bộ đếm nhận thưởng. Nó không được lưu làm ID bền vững giữa các lần chạy.

### 6.8. Hủy handle không phải phá asset toàn cục

`CancelHandle` có nhiệm vụ hủy request của handle và ngăn completion callback tương ứng, kể cả khi completion đang được trì hoãn. Không suy diễn từ đó rằng mọi hoạt động I/O chung với request khác lập tức dừng hoặc asset bị gỡ khỏi mọi nơi. [FStreamableHandle, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle?application_version=5.5)

Code vẫn tăng serial trước khi hủy. Đó là quy tắc ownership dễ audit: việc đóng hoặc đổi quầy tự vô hiệu hóa quyền áp dụng của thế hệ trước, thay vì chỉ hy vọng callback không bao giờ xuất hiện.

`ClearStation` được phép gọi lặp. Serial có thể tiếp tục tăng, nhưng bộ hiển thị vẫn rỗng và quầy không tự tạo thêm request. Không yêu cầu các lần Clear liên tiếp phải cho cùng số serial.

## 7. Dựng fixture trong Editor và nối đường điều khiển

### 7.1. Chuẩn bị source và asset

1. Thêm ba tệp đúng tên vào module game C++ của project.
2. Đổi macro export và kiểm tra dependency của module.
3. Build bằng cấu hình Editor của project. Nếu UHT hoặc compiler lỗi, dừng phần chạy và ghi lỗi đầu tiên.
4. Tạo hai Blueprint class kế thừa `UExhibitStyle`, đặt Caption tương ứng Chuông gió và Vườn hình học.
5. Chuẩn bị hai mesh khác hình rõ rệt, đặt pivot và kích thước phù hợp để quan sát trên cùng một quầy.
6. Đặt `AGalleryAssetStation` vào một level kiểm thử đơn giản.
7. Để `bLoadOnBeginPlay=false` cho lượt quan sát khởi đầu.
8. Gán bộ A vào hai field Selection của instance quầy, không gán trực tiếp mesh vào component PreviewMesh.
9. Đặt camera sao cho nhìn được mesh và Text Render; điều chỉnh vị trí camera hoặc vị trí cả quầy, không thêm Tick để quay chữ trong phạm vi bài.

Nhớ compile và save các Blueprint style. Nếu picker không thấy lớp, kiểm tra lớp cơ sở có `Blueprintable`, build Editor đã thành công và bạn đang chọn soft class, không phải một object reference tới asset Blueprint theo nghĩa khác.

### 7.2. Một graph điều khiển tối thiểu

Trong Level Blueprint của level test, tạo reference đến đúng Actor quầy đã đặt. Với một project mà Level Blueprint nhận được input từ người chơi, nối:

| Sự kiện kiểm thử | Chuỗi thao tác | Ý nghĩa |
|---|---|---|
| Phím 1 | RequestSelected | Mở bộ đang được chọn |
| Phím 2 | ClearStation | Đóng quầy |
| Phím 3 | ConfigureSelection với hai soft reference của B; nếu true thì RequestSelected | Đổi sang B bằng API được hỗ trợ |
| Phím 4 | GetStationReport rồi Print String | Xem trạng thái hiện tại |
| Phím 5 | ConfigureSelection với bộ A; nếu true thì RequestSelected | Quay lại A |

Nếu project dùng một hệ thống input khác hoặc phím bị UI tiêu thụ, nối cùng bốn lời gọi vào những nút của giao diện kiểm thử đã có. Không xem việc “phím không nhận” là lỗi streamable manager. Trước tiên đặt một Print String ngắn ngay sau sự kiện input để xác nhận đường gọi thực sự chạy.

Các giá trị của B phải là pin hoặc biến **Soft Object Reference** đến Static Mesh và **Soft Class Reference** đến ExhibitStyle. Không đổi biến sang Object Reference rồi load trước chỉ để nối được pin. Tại thời điểm gọi ConfigureSelection, B chỉ là một lựa chọn mới.

Graph này chỉ là bộ điều khiển test của một instance cụ thể. Không dùng Get All Actors of Class ở mỗi frame, không thêm một quầy thứ hai rồi không biết đang gửi lệnh đến quầy nào.

### 7.3. Lượt chạy chức năng cơ bản

Với một phiên test mới:

1. Mở báo cáo trước yêu cầu. Kỳ vọng Idle, LoadedMesh và LoadedStyleClass chưa có.
2. Gọi RequestSelected đúng một lần.
3. Quan sát Loading nếu có đủ khoảng chờ để thấy. Không bắt buộc mắt người phải thấy trạng thái này khi asset đã nóng.
4. Đợi kết quả, rồi lấy báo cáo. Kỳ vọng Ready với bộ A và caption Chuông gió.
5. Gọi ClearStation.
6. Lấy báo cáo. Kỳ vọng Idle, không giữ kết quả trong hai field Loaded, preview rỗng và caption rỗng.
7. Gọi ClearStation thêm một lần. Kỳ vọng vẫn rỗng, không tự tải lại.
8. Gọi RequestSelected. Kỳ vọng có thể nhận lại bộ A vì lựa chọn cấu hình chưa bị xóa.
9. Gọi ConfigureSelection với B rồi RequestSelected.
10. Kỳ vọng chỉ bộ B được hiển thị sau thành công, không có mesh A đi với caption B trong trạng thái Ready.

Serial trong báo cáo là dữ kiện chẩn đoán. Các hàm dọn và nhánh thất bại có thể làm nó tăng thêm. Đừng viết test yêu cầu số serial cụ thể cho mọi thao tác; hãy kiểm tra rằng yêu cầu cũ không được quyền thay đổi kết quả mới.

## 8. Ma trận kiểm chứng và bằng chứng cần lưu

### 8.1. Bảng nghiệm thu chức năng

Tất cả hàng dưới đây bắt đầu ở trạng thái **NOT RUN** trong tài liệu này.

| Ca | Thiết lập / thao tác | Kết quả kỳ vọng | Quan sát hiện có |
|---|---|---|---|
| F01 | Khởi đầu với auto load tắt | Idle, preview rỗng, chưa có bộ Loaded | NOT RUN |
| F02 | Yêu cầu bộ A hợp lệ | Ready, mesh A, caption Chuông gió | NOT RUN |
| F03 | Xóa lựa chọn style rồi yêu cầu | Failed, không hiển thị nửa bộ mesh | NOT RUN |
| F04 | Chọn style có Caption rỗng rồi yêu cầu | Failed với lý do cấu hình caption | NOT RUN |
| F05 | Clear khi đang chờ | Idle và không bị kết quả cũ mở lại | NOT RUN |
| F06 | Chọn B khi A chưa xong, rồi yêu cầu B | Chỉ kết quả thế hệ B được áp dụng | NOT RUN |
| F07 | Clear hai lần sau Ready | Preview rỗng cả hai lần, không request tự phát | NOT RUN |
| F08 | Yêu cầu lại A đã được dùng | Thành công hợp lệ, không giả định thời gian tải | NOT RUN |
| F09 | Kết thúc play khi request còn chờ | Không cập nhật quầy đã EndPlay | NOT RUN |
| F10 | Bản đóng gói test với đủ nội dung | Hai bộ có thể được yêu cầu ở runtime | NOT RUN |

F05 và F06 đòi hỏi có giao thoa thực sự để kiểm chứng runtime. Nếu A đã ở bộ nhớ và hoàn tất trước thao tác kế tiếp, ghi “chưa tạo được trường hợp request còn chờ”, không đánh PASS cho nhánh giao thoa chỉ vì không có lỗi.

Bạn có thể kiểm tra thêm bất biến trong code: serial đổi trước cancel; callback so sánh serial trước đọc field Pending; callback cũ không release ActiveHandle mới. Đó là bằng chứng đọc mã, phải ghi khác với bằng chứng đã thực thi ca runtime.

### 8.2. Ca thất bại không được ngụy trang thành ca thành công

Có ba lớp lỗi cần tách:

- **Thiếu cấu hình:** Một soft reference là None; chương trình từ chối trước khi gửi request.
- **Không có kết quả sử dụng được:** Request đã hoàn tất nhưng một đích không resolve; cần kiểm tra nội dung, đường dẫn và bản build.
- **Không đáp ứng hợp đồng mẫu:** Lớp đã tải nhưng Caption rỗng, hoặc không thể áp dụng mesh lên component.

Mỗi lớp có bằng chứng khác nhau. Không thử ca thiếu asset bằng cách để cả hai field là None rồi kết luận đã kiểm tra được lỗi cook. Không thử ca caption rỗng bằng cách cố nối sai kiểu pin và coi lỗi compiler là kết quả runtime.

Nếu cần chủ động kiểm tra thiếu nội dung trong bản đóng gói, tạo cấu hình test riêng và theo dõi chính xác asset nào không được phân phối. Không xóa asset đang dùng trong project chính chỉ để tạo lỗi.

### 8.3. Mẫu biên bản một lượt kiểm thử

```text
Phiên bản UE đầy đủ:
Target / configuration:
Level test:
Bản Editor hay packaged:
Hai asset và hai lớp fixture được chọn:
Asset editor đã mở trước lượt này:
Ca được thực hiện:
Các thao tác theo thứ tự:
State / report trước thao tác:
State / report sau thao tác:
Mesh và caption thực tế:
Log hoặc lỗi đầu tiên:
Kết luận: PASS / FAIL / CHƯA ĐỦ ĐIỀU KIỆN
Điều chưa được kiểm chứng:
```

Một ảnh cuối quầy hiển thị đúng không đủ chứng minh ca hủy. Cần ghi thao tác hủy và khoảng trạng thái liên quan. Ngược lại, một ảnh preview rỗng không đủ chứng minh bộ nhớ tài nguyên đã được hệ thống thu hồi.

### 8.4. Cổng dừng trước khi nghiệm thu

Không dùng một trạng thái Ready cuối lượt thay thế mọi chứng cứ cần thu. Bảng dưới là kế hoạch chưa chạy; các ca F01–F10 giữ nguyên dữ kiện ở mục 8.1.

| Cổng | Chứng cứ cần có | Trạng thái hiện có |
|---|---|---|
| Tích hợp | Engine patch/build đầy đủ, target/configuration, ba tệp và dependency; log UHT/build không lỗi liên quan | NOT RUN |
| Lựa chọn và kết quả | Ghi riêng F01–F04, mesh/class thực tế, caption và nhánh từ chối; không đồng nhất None với asset thất bại khi tải | NOT RUN |
| Quyền của request | F05/F06 có bằng chứng request còn chờ và thứ tự đóng/đổi; nếu không tạo được giao thoa thì ghi CHƯA ĐỦ ĐIỀU KIỆN | NOT RUN |
| Dọn và kết thúc | F07/F09 ghi preview cùng các field Loaded đã dọn; không dùng IsValid của soft cấu hình để phán leak | NOT RUN |
| Phân phối | F10 gắn với đúng bản packaged mới, cấu hình cook và nội dung thật sự có trong output | NOT RUN |
| Hiệu năng | Điều kiện nóng/lạnh, thiết bị, dependency và phép đo được mô tả riêng; chưa đo thì không công bố mức cải thiện | NOT RUN |

Build lỗi thì dừng trước các cổng runtime, giữ lỗi đầu tiên thay vì đoán kết quả callback. Lượt chạy không tạo được chờ thật không chứng minh đã thử callback đến muộn. Mã đọc có thể cho thấy thứ tự serial/cancel/property/release, nhưng chỉ bản chạy đã ghi điều kiện mới cung cấp bằng chứng hành vi của môi trường ấy.

## 9. Tách loaded, retained và thực sự được thu hồi

### 9.1. Bốn danh sách khác nhau khi dọn quầy

Khi debug, lập bốn danh sách:

1. **Lựa chọn cấu hình:** MeshToLoad, StyleToLoad.
2. **Request đang được quản lý:** ActiveHandle và hai snapshot Pending.
3. **Kết quả quầy đang giữ:** LoadedMesh, LoadedStyleClass.
4. **Nơi sử dụng kết quả:** PreviewMesh đang tham chiếu mesh, cùng các phụ thuộc của nội dung ấy.

Clear giữ danh sách thứ nhất, dọn ba danh sách sau trong phạm vi của quầy. Cấu hình được giữ để khách có thể mở lại cùng bộ mà không chọn lại.

Nếu muốn thao tác “quên lựa chọn”, tạo API riêng hoặc gọi ConfigureSelection với hai soft reference rỗng. Đừng âm thầm xóa lựa chọn sau mỗi Clear rồi khiến lần mở lại luôn thất bại.

### 9.2. Không đặt thời hạn thu hồi giả

Sau Clear, bạn có thể quan sát soft pointer cấu hình vẫn valid. Nguyên nhân có thể là quầy khác, cửa sổ asset Editor, transaction, hệ thống khác hoặc dependency đang giữ nội dung.

Kết luận hợp lệ của ca mẫu là: “quầy đã bỏ những cạnh được liệt kê trong code và không còn áp dụng nội dung ấy”. Kết luận không hợp lệ là: “toàn project đã giải phóng mesh sau đúng một frame”.

Không gọi một thao tác GC thủ công trong mỗi lần Clear rồi dùng nó để che lỗi quyền giữ. Trước tiên kiểm kê nguồn tham chiếu; sau đó dùng công cụ bộ nhớ của phiên bản engine và điều kiện chạy phù hợp nếu mục tiêu là đo việc thu hồi.

### 9.3. Soft ở mép ngoài không làm mọi dependency bên trong thành soft

Giả sử BP_Style_Bell sau này có thêm một property object reference mạnh tới một texture lớn. Việc quầy chọn style bằng soft class không tự biến property bên trong style thành soft. Sau khi lớp được tải, những dependency của lớp vẫn phải được xem xét.

Tương tự, mesh có material và nội dung liên quan. Đừng đánh giá chi phí chỉ bằng kích thước một property trên quầy. Quyết định chia nội dung cần nhìn cả đồ thị asset.

Ca hiện tại cố ý để style chỉ chứa Caption để giảm nhiễu khi học. Khi mở rộng, thêm từng dependency có chủ đích và ghi ảnh hưởng của nó, không đưa một thư viện lớn vào class defaults rồi kết luận soft reference “không có tác dụng”.

## 10. Nội dung runtime và nội dung được cook là hai lớp kiểm tra

Soft reference là một phần của chiến lược tham chiếu. Nó không thay cho việc xác nhận asset cần thiết được đưa vào bản phân phối đúng nền tảng và không bị quy tắc loại trừ.

Công cụ cook có các lựa chọn ảnh hưởng tới việc đi theo soft references. Khi một asset dùng được trong Editor nhưng thiếu ở bản đóng gói, phải kiểm tra cấu hình cook và log thay vì chỉ thêm tải đồng bộ. [Cooking Content](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-in-unreal-engine)

Quy trình chẩn đoán cho chính fixture:

1. Xác nhận tên và loại asset thực tế đang được chọn trong hai soft property.
2. Xác nhận Blueprint style đã compile/save và tham chiếu không trỏ tới nội dung test không được phân phối.
3. Xác nhận level chứa fixture có trong cấu hình build test.
4. Kiểm tra quy tắc cook, các loại trừ và kết quả đóng gói của project.
5. Chạy bản test ngoài Editor với cùng thao tác mở A và B.
6. Đối chiếu callback, report và log lỗi của chính bản đó.
7. Chỉ bổ sung quy tắc phân phối có phạm vi rõ khi đã biết lý do thiếu, không thêm toàn bộ thư mục dự án vào luôn-cook như một cách che vấn đề.

Nếu dự án có catalog lớn, nhiều nhóm nội dung hoặc chính sách chunk, Asset Manager cung cấp tầng quản lý và audit phù hợp hơn một quầy tự giữ danh sách mọi asset. Điều đó không biến lớp style của bài thành Primary Asset một cách tự động. [Asset Management](https://dev.epicgames.com/documentation/unreal-engine/asset-management-in-unreal-engine)

Một đường dẫn được ghép từ chuỗi ở runtime còn cần kế hoạch discovery và cook rõ ràng. Bài dùng property do designer chọn để giữ dữ liệu dễ kiểm tra; không khuyến khích rải chuỗi đường dẫn thủ công khắp gameplay code.

## 11. Đánh giá hiệu năng mà không tự hứa quá mức

Ca mẫu chưa có số đo. Khi so sánh, giữ cùng nội dung, dependency, thiết bị, target, configuration và thứ tự thao tác; ghi rõ asset đã mở hay tải trước lượt hay chưa.

Đo riêng thời gian tới Ready, công việc trên các frame liên quan và bộ nhớ trong lúc dùng/sau khi bỏ quyền giữ. On-demand có thể chuyển thời gian chờ từ mở level sang mở quầy; không gọi request từ Tick để che thời gian chờ.

Nếu cần thumbnail trước mesh chi tiết, hãy định nghĩa lại các mức sẵn sàng và ownership, không chỉ bỏ một kiểm tra null.

## 12. Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân | Hệ quả thực tế | Cách sửa cụ thể |
|---|---|---|---|
| Gọi Get rồi dereference ngay | Nhầm phép resolve với yêu cầu tải | Lượt đầu có thể rỗng dù lượt sau tình cờ dùng được asset Editor đã mở | Gửi request, kiểm tra từng kết quả ở callback hiện hành rồi mới dùng |
| Cho rằng IsPending là đang tải | Đồng nhất trạng thái soft pointer với state của quầy | Spinner hiện dù quầy chưa gửi request | Chỉ đặt State Loading khi bắt đầu quy trình do quầy quản lý |
| Chọn Blueprint bằng soft object rồi dùng như class | Không phân biệt asset Blueprint với lớp tương thích | Kết quả sai loại hoặc phải cast vòng vèo | Dùng TSoftClassPtr với lớp cơ sở UExhibitStyle và giữ picker đúng kiểu |
| Quên StartStalledHandle | Handle được tạo stalled nhưng chưa có bước bắt đầu | Quầy giữ Loading mà request không khởi động | Lưu handle rồi gọi StartStalledHandle đúng một lần trên handle đó |
| Thay cấu hình trực tiếp lúc chờ | Callback đọc dữ kiện không còn thuộc request | Mesh của A có thể bị ghép với lựa chọn B | Dùng ConfigureSelection và snapshot Pending tại thời điểm request |
| Chỉ kiểm tra Actor còn sống | Bỏ qua quyền của thế hệ và trạng thái lượt xem | Kết quả cũ có thể mở lại hoặc ghi đè quầy mới | Kiểm tra bEndingPlay, serial và State trước đọc Pending hoặc áp dụng |
| Release trước khi tạo cạnh giữ kết quả | Quyền giữ giữa tải và dùng bị bỏ trống | Hành vi phụ thuộc một chủ thể ngoài ý muốn còn giữ asset | Gán property mạnh và component trước khi release handle |
| Clear chỉ reset soft reference | Nhầm lựa chọn cấu hình với nơi dùng và nơi giữ | Preview còn mesh hoặc lần mở lại mất lựa chọn | Dọn component, Loaded, Pending và handle; chỉ xóa cấu hình bằng API có chủ đích |
| Completion được coi là thành công toàn bộ | Không kiểm tra từng đích và hợp đồng caption | Một nửa bộ hợp lệ bị dùng như Ready hoàn chỉnh | Xác nhận mesh, class, Defaults, Caption và kết quả SetStaticMesh |
| Ghi class defaults thành dữ liệu phiên | Coi CDO dùng chung là instance riêng | Hai quầy có thể ảnh hưởng cùng một mặc định | Chỉ đọc CDO; trạng thái mutable cần instance hoặc mô hình có ownership riêng |
| Thêm LoadSynchronous vào Tick hoặc WaitUntilComplete ngay sau request | Ép đường chờ async thành chặn ở phía gọi | Công việc nhạy với frame bị chặn, trong khi lỗi cấu hình chưa được sửa | Đặt điểm yêu cầu chủ động, giữ callback và không chờ đồng bộ trong giao diện |
| Thấy Editor chạy là kết luận packaged đủ | Asset có trong Editor chưa chứng minh output cook chứa nó | Bản phân phối không resolve được đích | Kiểm tra log, quy tắc cook và chạy đúng bản packaged riêng |
| Soft pointer vẫn valid sau Clear bị coi là leak | Bỏ qua các chủ thể khác và điều kiện Editor | Chẩn đoán sai nguồn giữ hoặc hứa thu hồi quá sớm | Kiểm kê mọi cạnh liên quan; chỉ kết luận về phần quầy đã dọn |
| Tăng priority mọi request để chữa tất cả | Không xác định tải nào thật sự ưu tiên và chưa đo tranh chấp | Không giải thích được chi phí, không chứng minh thời gian đáp ứng tốt hơn | Đo cùng điều kiện, phân loại nhu cầu và bỏ tải không cần trước khi chỉnh priority |

Mỗi lỗi nên có một phép đối chiếu nhỏ. Ví dụ với lỗi snapshot, tìm mọi nơi đọc MeshToLoad sau thời điểm tạo request. Với lỗi quyền giữ, tìm cả nơi component nhận mesh, không chỉ field LoadedMesh.

## 13. Bài thực hành độc lập

Không nhìn phần gợi ý trước khi trả lời. Mỗi bài cần một sản phẩm nhỏ có thể kiểm tra, không chỉ chép lại định nghĩa.

### Bài 1. Chọn kiểu theo đúng đích

Một quầy cần lưu bốn thứ: mesh chưa mở, lớp style chưa mở, mesh đã được nhận để dùng và Actor quầy khác đang tồn tại nhưng không muốn giữ sống. Chọn kiểu tham chiếu cho từng thứ, nói rõ field nào cần được engine theo dõi và vì sao không dùng cùng một kiểu cho cả bốn.

**Đầu ra:** Bảng bốn hàng và một đoạn khai báo minh họa.

### Bài 2. Lập bảng quyền áp dụng của callback

Xét thứ tự giả định: tạo yêu cầu A với serial 20; Clear làm serial đổi; ConfigureSelection B; tạo yêu cầu B; completion A được đưa tới; completion B được đưa tới.

Không cần đoán số cuối cùng sau các hàm dọn nội bộ. Hãy đánh dấu callback nào có quyền áp dụng và callback nào có quyền release handle hiện hành. Giải thích vì sao callback A không được reset ActiveHandle của B.

**Đầu ra:** Bảng từng sự kiện và kết quả kiểm tra quyền sở hữu.

### Bài 3. Chẩn đoán một kết luận sai về bộ nhớ

Sau Clear, report cho biết LoadedMesh và LoadedStyleClass rỗng, component không có mesh. Tuy vậy, soft reference cấu hình đến mesh vẫn valid và process memory chưa giảm thấy rõ.

Viết một kết luận đúng về những gì đã chứng minh, hai giả thuyết cần kiểm tra tiếp và một kết luận bạn tuyệt đối chưa được đưa ra.

**Đầu ra:** Biên bản tối đa một trang, tách quan sát khỏi giả thuyết.

### Bài 4. Thay Caption rỗng bằng chính sách có chủ đích

Sản phẩm quyết định chấp nhận style có Caption rỗng và hiển thị “Chưa có chú thích”. Hãy mô tả đúng nơi sửa, giá trị nào vẫn phải được kiểm tra và cách cập nhật ca F04.

Không được bỏ kiểm tra class rỗng hoặc cho Ready với mesh không tải được.

**Đầu ra:** Đoạn thay đổi logic cùng hai ca test: caption có dữ liệu và caption rỗng.

### Bài 5. Tách lỗi Editor khỏi lỗi phân phối

Bộ B chạy trong Editor nhưng không được tải trong bản đóng gói. Người khác đề xuất đổi mọi lời gọi thành LoadSynchronous.

Lập chuỗi chẩn đoán ít nhất năm bước, chỉ rõ dữ kiện nào làm bạn chọn nhánh cấu hình, nhánh định danh hay nhánh cook. Giải thích vì sao lời đề xuất chưa giải quyết được nguyên nhân.

**Đầu ra:** Sơ đồ quyết định hoặc checklist điều tra có điều kiện dừng.

### Bài 6. Thiết kế thêm thumbnail nhẹ

Quầy cần thumbnail trước khi tải mesh chi tiết. Đề xuất hai mức sẵn sàng, quyền giữ cho từng mức, hành vi khi người dùng đóng quầy giữa hai mức và tiêu chí không để thumbnail cũ đi với mesh mới.

Không cần viết thêm toàn bộ code. Không gọi cả hai mức Ready nếu chưa định nghĩa Ready có nghĩa gì.

**Đầu ra:** Sơ đồ trạng thái và bảng ownership cho một phiên lựa chọn.

## 14. Câu hỏi tự kiểm tra

1. Vì sao một soft reference chưa valid không đủ để kết luận “đang tải”?
2. Tại sao property chọn style là TSoftClassPtr nhưng property giữ kết quả lớp lại có thể là TSubclassOf?
3. Đọc Caption từ CDO có tạo một instance dữ liệu riêng cho mỗi quầy không?
4. Callback completion có bắt buộc đồng nghĩa tất cả đích đều tải thành công không?
5. Vì sao mẫu gán LoadedMesh và LoadedStyleClass trước khi release handle?
6. Vì sao Clear không xóa hai property lựa chọn cấu hình?
7. Khi Actor còn sống nhưng khách đã đóng quầy, kiểm tra UObject hợp lệ có đủ để cho callback áp dụng không?
8. Một lần mở A rồi mở lại A có phải phép đo hợp lệ cho chi phí tải lạnh của A không?

## 15. Đáp án và gợi ý đối chiếu

<details>
<summary>Gợi ý cho sáu bài thực hành</summary>

**Bài 1:** Mesh chưa mở dùng TSoftObjectPtr&lt;UStaticMesh&gt;; lớp style chưa mở dùng TSoftClassPtr&lt;UExhibitStyle&gt;. Mesh đã nhận để sử dụng lâu hơn callback nên có property TObjectPtr trên Actor reachable; component preview cũng tham chiếu mesh. Actor khác chỉ quan sát dùng TWeakObjectPtr và kiểm tra trước truy cập. Khác biệt chính là định danh chưa tải, lớp chứ không phải instance, quyền giữ mạnh và quan sát không sở hữu.

**Bài 2:** Clear và ConfigureSelection làm thế hệ A hết hiệu lực. Completion A phải bị chặn trước khi đọc Pending hoặc sửa bất kỳ field nào của B. Nó không có quyền reset handle hiện hành, vì field ấy lúc này có thể thuộc B. Completion B chỉ được áp dụng nếu serial vẫn khớp, quầy chưa EndPlay, State còn Loading và kết quả hợp lệ. Không cần gắn cứng số serial cuối; cần bảo toàn quan hệ “callback thuộc đúng thế hệ”.

**Bài 3:** Đã chứng minh những cạnh do quầy liệt kê đã được dọn và preview không còn dùng mesh. Cần kiểm tra nơi khác đang giữ mesh và điều kiện của Editor hoặc lượt quan sát bộ nhớ. Chưa được kết luận quầy leak chỉ từ pointer valid; cũng chưa được kết luận toàn hệ thống đã thu hồi mesh. Một số đo process memory không chỉ chứa tài nguyên riêng của quầy.

**Bài 4:** Giữ kiểm tra Defaults hợp lệ, bỏ Caption rỗng khỏi điều kiện thất bại và tạo FText hiển thị bằng nhánh chọn Caption hoặc fallback. Không sửa CDO để ghi fallback. F04 mới phải cho Ready khi mesh, class và Defaults hợp lệ nhưng Caption rỗng, với chuỗi fallback đúng. Ca caption có dữ liệu vẫn phải giữ nguyên nội dung do designer đặt.

**Bài 5:** Xác nhận soft property thực tế của B; xác nhận asset/class còn tồn tại và đã save; xác nhận level/configuration test; xem log cook và quy tắc loại trừ; chạy đúng bản packaged mới và lấy report của callback. Nếu định danh đúng nhưng nội dung không có trong output phân phối, sửa kế hoạch cook có phạm vi rõ. Tải đồng bộ không tạo ra asset không được phân phối, đồng thời thêm nguy cơ chặn ở điểm gọi.

**Bài 6:** Một đáp án hợp lý có mức PreviewReady cho thumbnail và DetailReady cho mesh với caption khớp cùng lựa chọn. Cả hai mang cùng mã thế hệ hoặc một khóa lựa chọn không thay đổi trong phiên. Mỗi mức có quyền giữ rõ ràng và callback kiểm tra mã trước áp dụng. Clear vô hiệu hóa cả hai mức và dọn các cạnh do quầy sở hữu. Thumbnail cũ không được dùng như bằng chứng mesh mới đã sẵn sàng.

</details>

<details>
<summary>Đối chiếu tám câu tự kiểm tra</summary>

1. Chưa valid có thể chỉ là một định danh chưa được yêu cầu tải, hoặc đang không có kết quả trong bộ nhớ. Trạng thái Loading phải đến từ quy trình của ứng dụng.
2. Field chọn mô tả một lớp chưa cần tải. Field kết quả dùng để giữ lớp đã chấp nhận trong thời gian dùng; hai field khác vai trò, không phải thay kiểu ngẫu nhiên.
3. Không. Đây là đọc mặc định của lớp dùng chung. Dữ liệu mutable riêng cần instance hoặc một nơi lưu trạng thái có ownership khác.
4. Không. Code phải kiểm tra từng đích và cả hợp đồng sử dụng; một phần của nhóm có thể không cho kết quả dùng được.
5. Vì phần hiển thị còn cần tài nguyên sau callback; quyền giữ phải chuyển rõ từ giai đoạn request sang giai đoạn dùng trước khi bỏ handle.
6. Vì đóng quầy và quên lựa chọn là hai thao tác khác nhau. Giữ cấu hình cho phép mở lại mà không chọn lại.
7. Không. Callback phải còn thuộc thế hệ hiện hành và trạng thái cho phép; Actor sống không phục hồi một yêu cầu đã bị đóng.
8. Không tự động. Lượt sau có thể dùng nội dung đã ở bộ nhớ hoặc cache. Phải ghi điều kiện trước lượt và không gọi kết quả đó là tải lạnh nếu chưa thiết lập được điều kiện tương ứng.

</details>

## 16. Checklist nghiệm thu

- [ ] Phân biệt được asset mesh, lớp Blueprint style và Actor quầy.
- [ ] Giữ đúng soft object reference và soft class reference trong cấu hình.
- [ ] Không dùng Get như một lời gọi tải.
- [ ] Không đồng nhất IsPending với State Loading.
- [ ] Có snapshot của lựa chọn ở thời điểm request.
- [ ] Lưu handle trước khi bắt đầu request stalled.
- [ ] Callback kiểm tra thế hệ trước khi đọc và áp dụng kết quả.
- [ ] Kiểm tra riêng mesh, class, Defaults và chính sách caption.
- [ ] Giữ kết quả qua property thích hợp trước release handle.
- [ ] Dọn cả component đang dùng lẫn những property Loaded.
- [ ] Phân biệt Clear với việc quên lựa chọn cấu hình.
- [ ] Không sửa CDO thành trạng thái riêng của quầy.
- [ ] Ghi kết quả Editor và packaged thành hai nhóm chứng cứ khác nhau.
- [ ] Không báo các ca giao thoa đã PASS nếu chưa tạo được điều kiện.
- [ ] Không hứa thời gian thu hồi asset sau Clear.
- [ ] Không báo đã build, chạy hoặc đo hiệu năng nếu chưa thực hiện.

## 17. Tài liệu tham khảo chính thức

Đối chiếu trang và phiên bản API với engine đang cài. RequestAsyncLoad, TSoftClassPtr, FStreamableHandle và ReleaseHandle bên dưới đã được đối chiếu trên trang UE 5.5; các guide không ghim phiên bản đang hiển thị UE 5.9 khi biên soạn. Chúng giải thích hợp đồng, không chứng nhận ba tệp đã build trên một engine nào. Những lời gọi, tên module và ownership trong ca mẫu là một thiết kế học tập cụ thể, không phải bản sao hệ thống sản xuất của Epic.

- [Object Pointers](https://dev.epicgames.com/documentation/unreal-engine/object-pointers-in-unreal-engine?lang=en-US): Chọn loại tham chiếu theo vai trò.
- [TSoftClassPtr, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/CoreUObject/UObject/TSoftClassPtr?application_version=5.5): Các phép resolve và định danh của soft class.
- [RequestAsyncLoad, API UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Engine/FStreamableManager/RequestAsyncLoad?application_version=5.5): Nhóm đích, delegate và tùy chọn request.
- [FStreamableHandle, API UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle?application_version=5.5): Start, cancel và trạng thái handle.
- [ReleaseHandle](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FStreamableHandle/ReleaseHandle?application_version=5.5): Phạm vi của việc release.
- [Delegates](https://dev.epicgames.com/documentation/en-us/unreal-engine/delegates-and-lambda-functions-in-unreal-engine): Bind UObject và payload.
- [Asset Management](https://dev.epicgames.com/documentation/unreal-engine/asset-management-in-unreal-engine): Tầng quản lý nội dung và phân biệt lớp với asset instance.
- [Cooking Content](https://dev.epicgames.com/documentation/en-us/unreal-engine/cooking-content-in-unreal-engine): Nội dung đầu ra cho nền tảng đích.

