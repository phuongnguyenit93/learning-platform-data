# Xây lớp C++ cho bệ di chuyển và cung cấp tham số cho Blueprint con

> **Trọng tâm bài học:** C++ giữ hợp đồng chuyển động, kiểm tra dữ liệu và quyền ghi transform; Blueprint con chọn hình thức và các tham số mà hợp đồng cho phép. **Nguyên tắc cốt lõi:** Một bệ nhìn như đang chạy chưa chứng minh phần va chạm chạy đúng, và một Actor chuyển động đúng trong phiên đơn máy chưa phải là bệ chở nhân vật hay bệ multiplayer hoàn chỉnh.

## Mục tiêu học tập

Hoàn thành bài khi bạn có thể:

1. Giải thích vì sao mốc A lấy trong `BeginPlay`, không lấy ở constructor hay mỗi Tick.
2. Tạo đúng cây component và phân biệt con trỏ component với dữ liệu cấu hình của component.
3. Chọn specifier để sửa tham số trong Details nhưng không ghi trực tiếp từ Blueprint graph.
4. Tính tọa độ kỳ vọng từ offset, thời lượng và thời gian đang chạy.
5. Chứng minh Blueprint con chỉ có một chủ sở hữu chuyển động, không thêm Timeline cùng ghi transform.
6. Thiết kế ca biên cho dữ liệu sai, frame cuối vượt thời lượng, pause và vật chặn.
7. Phân biệt kết quả chuyển động của root với khả năng chở nhân vật hoặc đồng bộ mạng.

## 1. Bài toán, đầu ra và giới hạn

Trong một phòng triển lãm ảo, bệ trưng bày cần đưa một mô hình từ vị trí A sang vị trí B trong thời gian được cấu hình. Người thiết kế muốn tạo nhiều biến thể bệ bằng Blueprint mà không sao chép thuật toán sang từng Event Graph.

Ta xây lớp `AExhibitMovingPlatform` cho Unreal Engine 5.6:

- Một `UBoxComponent` làm root và đại diện hình học va chạm.
- Một `UStaticMeshComponent` con chỉ để hiển thị.
- Offset theo **trục thế giới**, tính bằng centimet.
- Thời lượng một chuyến, tính bằng giây.
- Tự chạy hoặc đợi lệnh; có tạm dừng và tiếp tục.
- Nội suy từ hai mốc cố định, chặn thời gian ở cuối chuyến.
- Nếu sweep gặp vật chặn, dừng ở trạng thái `Blocked`; không xuyên qua vật để cố đạt đích.
- Tham số không hợp lệ khiến bệ không bắt đầu chuyển động.

**Quyết định phạm vi:** Một phiên Play chỉ có một chuyến A → B. Bài không cài tự quay về, vòng lặp, đường cong, xoay bệ, nâng vật lý, lưu trò chơi hoặc mạng. Muốn chạy lại ca độc lập, kết thúc Play và mở phiên mới. Giới hạn này giúp kiểm tra rõ endpoint, pause và collision trước khi mở rộng.

Đây là mẫu học tập trong module phát triển trò chơi bằng Unreal Engine, không phải phần mềm điều khiển thiết bị thật. Bệ dùng cho vật trưng bày ảo, chưa có bảo đảm chở người chơi, đẩy rigid body hay xử lý kẹt vật thể.

**Tình trạng minh chứng:** Mã và các bảng bên dưới là thiết kế để người học thực hiện. Bài không khẳng định đã biên dịch, mở Unreal Editor, chạy PIE, đo hiệu năng hoặc đóng gói. Tất cả tọa độ và kết quả ghi “kỳ vọng” là phép tính hoặc tiêu chí kiểm thử, không phải log đã đo.

### 1.1. Điều kiện trước khi bắt đầu

Có dự án C++ UE 5.6, toolchain phù hợp và một level thử riêng. Bạn cần biết tạo Actor C++, đọc header/source và tạo Blueprint con. Dùng một mesh bệ có sẵn được phép dùng; bài không đòi plugin hay Starter Content.

Epic hướng dẫn tạo lớp trong [Programming Quick Start UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-cpp-quick-start?application_version=5.6). Mã dưới đây là phương án riêng cho bệ triển lãm; hãy thực hành trên bản sao hoặc nhánh thử của dự án.

## 2. Chia trách nhiệm giữa C++ và Blueprint

### 2.1. Hợp đồng của lớp nền

| Trách nhiệm | Nơi sở hữu | Lý do |
|---|---|---|
| Chốt A, B và thời lượng thực thi | C++ khi bắt đầu Play | Không thay đích ngầm giữa chuyến |
| Tính alpha và vị trí mục tiêu | C++ Tick | Có một thuật toán cho mọi biến thể |
| Chuyển trạng thái | C++ | Không cần phối hợp nhiều biến bool dễ mâu thuẫn |
| Chặn dữ liệu ngoài miền học tập | C++ | Giao diện editor không phải lớp bảo vệ runtime |
| Chính sách query collision | C++ | Mesh trang trí không được vô tình trở thành collider thứ hai |
| Mesh, material, bố cục trang trí | Blueprint con | Người thiết kế thay hình thức mà không sửa thuật toán |
| Offset, thời lượng, tự chạy | Class Defaults hoặc Details của instance | Cho phép tái sử dụng cùng lớp |
| Gọi pause/resume | Một controller của level hoặc UI | Chỉ yêu cầu hành động, không tự tính vị trí |
| Đọc trạng thái | Blueprint | Hiển thị nhãn hoặc hỗ trợ kiểm thử |

Blueprint con **không** thêm Event Tick, Timeline, Sequencer track hoặc Construction Script để di chuyển root khi Play. Một dòng `SetActorLocation` khác cũng có thể làm sai phép nội suy dù mã C++ vẫn đang chạy.

### 2.2. Class Defaults không phải instance

Giá trị C++ → Class Defaults của Blueprint con → override của instance → snapshot lúc BeginPlay. Nếu C++ mặc định offset (300,0,0), Blueprint sửa (600,0,0), rồi instance sửa (0,400,0), instance dùng giá trị cuối cùng khi chốt chuyến.

Khi debug, xem instance đang chạy. Blueprint/instance còn override có thể không dùng default C++ mới như bạn tưởng.

### 2.3. Quyền sửa ở editor và quyền ghi trong graph là hai trục

| Khai báo | Ý nghĩa trong thiết kế này |
|---|---|
| `EditAnywhere, BlueprintReadOnly` | Sửa cấu hình qua Details; graph được đọc, không có setter trực tiếp |
| `VisibleAnywhere, BlueprintReadOnly` cho component | Hiện tham chiếu component kế thừa; không thay con trỏ bằng component khác |
| `VisibleInstanceOnly, BlueprintReadOnly, Transient` cho trạng thái | Quan sát trạng thái chạy; không coi là dữ liệu lưu bền |
| `UFUNCTION(BlueprintCallable)` | Graph gọi lệnh đã có kiểm tra trạng thái |
| `UFUNCTION(BlueprintPure)` | Đọc mốc đã chốt, không yêu cầu thay đổi chuyển động |

`BlueprintReadOnly` không làm một component trở thành bất biến. Nếu Blueprint lấy được tham chiếu component và gọi hàm thay transform, nó vẫn có thể vi phạm hợp đồng. Phân quyền reflection giúp giao diện rõ hơn, không thay thế quy tắc thiết kế.

Các specifier editor/Blueprint là hai nhóm khác nhau trong [Properties UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6). Không ghép `VisibleAnywhere` với `EditAnywhere` trên cùng một property.

## 3. Hình học, đơn vị và công thức

### 3.1. Cây component

```text
AExhibitMovingPlatform
└── CollisionBox : UBoxComponent [Root, Movable, QueryOnly]
    └── VisualMesh : UStaticMeshComponent [Movable, NoCollision]
        └── Trang trí con tùy chọn [NoCollision, không mô phỏng physics]
```

Root có hình học box để sweep kiểm tra đường di chuyển. Visual mesh đi theo root qua quan hệ attachment, không tự Tick để “đuổi theo” bệ.

Trong constructor dùng `CreateDefaultSubobject` và `SetupAttachment`. Không cần tự `RegisterComponent` cho các default subobject này. Cách phân biệt Scene Component, Primitive Component và attachment được giải thích trong [Components UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6).

Box mặc định có **half extent** `(100, 100, 10)` cm, tức kích thước đầy đủ `200 × 200 × 20` cm khi Actor scale bằng một. Đừng nhập 200 vào extent nếu bạn muốn chiều rộng đầy đủ là 200.

Visual có thể nằm trong hoặc khớp box tùy asset, nhưng các phần nhô ra ngoài box **không được sweep như một collider riêng**. Mẫu bài yêu cầu chỉnh visual khớp vỏ bệ để hình ảnh không hứa một diện tích đứng khác diện tích va chạm.

### 3.2. Offset không phải tọa độ đích

Ký hiệu:

- `A`: vị trí world của Actor tại lúc chuẩn bị chuyến trong `BeginPlay`.
- `D`: `TravelOffsetWorldCm`, một vector độ dời world-space.
- `B = A + D`: vị trí đích.
- `T`: thời lượng chuyến hợp lệ.
- `e`: thời gian tích lũy của các bước chuyển động đã hoàn tất, không gồm thời gian pause.
- `dt`: `DeltaSeconds` của bước hiện tại.
- `eNext = min(e + dt, T)`.
- `alpha = clamp(eNext / T, 0, 1)`.
- `Ptarget = A + alpha × (B - A)`.

Unreal mặc định biểu diễn độ dài bằng cm; bài dùng số giây cho thời gian và suy ra vận tốc từ cm/giây. Đổi cách hiển thị đơn vị không có nghĩa một số trần trong C++ tự đổi hệ đo. Xem [Units of Measurement UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.6).

Ví dụ riêng của bài:

```text
A = (200, 100, 50) cm
D = (300,   0,  0) cm
B = (500, 100, 50) cm
T = 2 s
Tốc độ trên đường thẳng khi không pause, không bị chặn:
|D| / T = 150 cm/s = 1,5 m/s
```

Actor yaw 90° không biến `D = (300, 0, 0)` thành chuyển động theo world Y. Tên `WorldCm` là lời nhắc rằng offset không ở hệ local. Nếu muốn local-space trong một bài mở rộng, phải đổi vector theo rotation lúc chốt mốc và nói rõ có áp dụng scale hay không.

### 3.3. Vì sao không nội suy từ vị trí hiện tại?

Sai với mục tiêu “đến B trong đúng T giây đang chạy”:

```cpp
// Khong dung cho hop dong thoi luong co dinh cua bai.
const FVector Next =
    FMath::Lerp(GetActorLocation(), EndWorld, 0.1);
```

Khoảng còn lại bị thu nhỏ theo số lần cập nhật; đổi số frame sẽ đổi quỹ đạo theo thời gian. Không có một mốc kết thúc theo `T` rõ ràng.

Cũng không dùng:

```cpp
// Sai: vua doi moc A moi frame, vua dung alpha tich luy.
StartWorld = GetActorLocation();
const FVector Next =
    FMath::Lerp(StartWorld, EndWorld, Alpha);
```

Đúng trong bài là giữ nguyên `StartWorld` và `EndWorld` suốt chuyến. Mỗi bước lấy một mẫu mới trên cùng đoạn thẳng. Việc lấy mẫu dựa trên tổng thời gian giúp kết quả ở cùng thời gian chủ động gần như tương đương khi chia frame khác nhau; nó **không** bảo đảm cùng số mẫu, cùng frame chạm vật hay tính xác định tuyệt đối giữa máy.

## 4. Luồng trạng thái và chính sách lỗi

```mermaid
flowchart TD
    A["Constructor: tao component"] --> B["BeginPlay: doc cau hinh"]
    B --> C{"Du lieu va cau truc hop le?"}
    C -- Khong --> I["Invalid: khong tick chuyen dong"]
    C -- Co --> D["Chot A, B, T; Ready"]
    D --> E{"Auto start hoac ResumeTravel?"}
    E -- Co --> F["Moving: bat Actor Tick"]
    E -- Chua --> D
    F --> G["Tinh eNext va alpha co clamp"]
    G --> H["Sweep root toi Ptarget"]
    H --> J{"Hit chan hoac bat dau xuyen?"}
    J -- Co --> K["Blocked: dung, khong tu thu lai"]
    J -- Khong --> L{"Dat cuoi chuyen?"}
    L -- Co --> M["Arrived: tat Actor Tick"]
    L -- Chua --> F
    F --> N["PauseTravel: Paused, tat Actor Tick"]
    N --> O["ResumeTravel: bat Tick, giu moc va e"]
    O --> F
```

Các trạng thái cuối `Arrived`, `Blocked` và `Invalid` không có lệnh resume. Điều này cố ý tránh:

- Tiếp tục ép bệ vào một vật cản mỗi frame.
- Teleport về A mà chưa kiểm tra khu vực A.
- Gọi “resume” nhưng thực ra bắt đầu lại với cấu hình mới.
- Che lỗi nhập liệu bằng cách tự chọn một giá trị khác.

Hàm lệnh trả `bool` để caller biết lệnh có được chấp nhận. Gọi pause hai lần không tạo hai lớp pause; lần thứ hai trả `false`. Không có hàng đợi lệnh.

### 4.1. Miền dữ liệu của mẫu

Đây là giới hạn do thiết kế bài học chọn, không phải giới hạn chung của Unreal:

| Dữ liệu | Miền được chấp nhận |
|---|---|
| Độ dài offset | Từ 1 đến 2.000 cm, số hữu hạn |
| Duration | Từ 0,1 đến 120 giây, số hữu hạn |
| Actor scale | `(1, 1, 1)` trong dung sai 0,001 |
| Box half extent | Mỗi thành phần dương, hữu hạn |
| Attachment của root | Không có parent |
| Mobility | Root và visual đều Movable |
| Physics simulation | Tắt ở root và visual |
| Vị trí A, B | Các thành phần hữu hạn |

Có thể đặt bệ tại tọa độ khác origin và xoay yaw để bố trí hình thức. Không dùng parent đang di chuyển, không thay transform/extent/physics trong chuyến. Lớp không theo dõi mọi thay đổi do script bên ngoài.

`ClampMin` và `ClampMax` chỉ là trợ giúp nhập liệu ở editor. Mẫu vẫn kiểm tra duration bằng mã thật; metadata không thay thế validation. Nguyên tắc metadata dành cho editor được nêu trong [Metadata Specifiers UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6).

## 5. Header hoàn chỉnh của lớp nền

Ví dụ giả định module dự án tên `ExhibitMotion`, nên export macro là `EXHIBITMOTION_API`. Nếu dự án của bạn tên khác, dùng macro export mà Unreal tạo sẵn cho module của bạn; không tạo một macro rỗng chỉ để làm biến mất lỗi build.

Hai file cùng tên lớp:

```text
Source/ExhibitMotion/ExhibitMovingPlatform.h
Source/ExhibitMotion/ExhibitMovingPlatform.cpp
```

Phần phụ thuộc cần có là các module runtime cơ bản `Core`, `CoreUObject` và `Engine`. Không thêm module editor hoặc plugin ngoài cho ví dụ này. Giữ các dependency khác đang cần trong dự án, không thay toàn bộ `Build.cs` bằng một đoạn rút gọn.

```cpp
// ExhibitMovingPlatform.h
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitMovingPlatform.generated.h"

class UBoxComponent;
class UStaticMeshComponent;

UENUM(BlueprintType)
enum class EExhibitPlatformState : uint8
{
    Uninitialized,
    Ready,
    Moving,
    Paused,
    Arrived,
    Blocked,
    Invalid
};

UCLASS(Blueprintable)
class EXHIBITMOTION_API AExhibitMovingPlatform : public AActor
{
    GENERATED_BODY()

public:
    AExhibitMovingPlatform();

    virtual void Tick(float DeltaSeconds) override;

    // Accepted only from Ready or Paused.
    UFUNCTION(BlueprintCallable, Category = "Exhibit|Control")
    bool ResumeTravel();

    // Accepted only from Moving.
    UFUNCTION(BlueprintCallable, Category = "Exhibit|Control")
    bool PauseTravel();

    UFUNCTION(BlueprintPure, Category = "Exhibit|Runtime")
    FVector GetStartWorld() const { return StartWorld; }

    UFUNCTION(BlueprintPure, Category = "Exhibit|Runtime")
    FVector GetEndWorld() const { return EndWorld; }

protected:
    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere, BlueprintReadOnly,
        Category = "Exhibit|Components",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<UBoxComponent> CollisionBox;

    UPROPERTY(VisibleAnywhere, BlueprintReadOnly,
        Category = "Exhibit|Components",
        meta = (AllowPrivateAccess = "true"))
    TObjectPtr<UStaticMeshComponent> VisualMesh;

    // World-space displacement in centimeters, not a world destination.
    UPROPERTY(EditAnywhere, BlueprintReadOnly,
        Category = "Exhibit|Travel",
        meta = (AllowPrivateAccess = "true"))
    FVector TravelOffsetWorldCm = FVector(300.0, 0.0, 0.0);

    UPROPERTY(EditAnywhere, BlueprintReadOnly,
        Category = "Exhibit|Travel",
        meta = (AllowPrivateAccess = "true",
            ClampMin = "0.1", ClampMax = "120.0",
            UIMin = "0.1", UIMax = "10.0"))
    float TravelDurationSeconds = 2.0f;

    UPROPERTY(EditAnywhere, BlueprintReadOnly,
        Category = "Exhibit|Travel",
        meta = (AllowPrivateAccess = "true"))
    bool bAutoStart = true;

    UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Transient,
        Category = "Exhibit|Runtime",
        meta = (AllowPrivateAccess = "true"))
    EExhibitPlatformState State =
        EExhibitPlatformState::Uninitialized;

    FVector StartWorld = FVector::ZeroVector;
    FVector EndWorld = FVector::ZeroVector;
    double ActiveDurationSeconds = 0.0;
    double ElapsedAcceptedSeconds = 0.0;

    bool ValidateConfiguration(FString& OutReason) const;
    void ApplyCollisionContract();
    void StopInvalid(const FString& Reason);
};
```

### 5.1. Những chi tiết không nên bỏ qua

- `generated.h` là include cuối cùng trong header; không sửa file generated bằng tay.
- Header dùng forward declaration, source include component để gọi phương thức.
- `TObjectPtr` có `UPROPERTY` giữ tham chiếu component trong hệ UObject.
- Getter trả mốc đã chốt; caller phải kiểm tra state, không dùng mốc lúc Uninitialized.
- Dữ liệu cấu hình khác với runtime snapshot; `Transient` không tự thêm SaveGame hoặc replication.

## 6. Source hoàn chỉnh và giải thích

```cpp
// ExhibitMovingPlatform.cpp
#include "ExhibitMovingPlatform.h"

#include "Components/BoxComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/EngineTypes.h"

DEFINE_LOG_CATEGORY_STATIC(LogExhibitPlatform, Log, All);

namespace
{
    bool IsFiniteVector(const FVector& Value)
    {
        return FMath::IsFinite(Value.X)
            && FMath::IsFinite(Value.Y)
            && FMath::IsFinite(Value.Z);
    }
}

AExhibitMovingPlatform::AExhibitMovingPlatform()
{
    PrimaryActorTick.bCanEverTick = true;
    PrimaryActorTick.bStartWithTickEnabled = false;
    PrimaryActorTick.TickGroup = TG_PrePhysics;

    bReplicates = false;

    CollisionBox =
        CreateDefaultSubobject<UBoxComponent>(TEXT("CollisionBox"));
    SetRootComponent(CollisionBox);
    CollisionBox->SetMobility(EComponentMobility::Movable);
    CollisionBox->InitBoxExtent(FVector(100.0, 100.0, 10.0));

    VisualMesh =
        CreateDefaultSubobject<UStaticMeshComponent>(TEXT("VisualMesh"));
    VisualMesh->SetupAttachment(CollisionBox);
    VisualMesh->SetMobility(EComponentMobility::Movable);

    ApplyCollisionContract();
}

void AExhibitMovingPlatform::ApplyCollisionContract()
{
    // A query-driven, non-simulating root, not a rigid-body lift.
    CollisionBox->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    CollisionBox->SetCollisionObjectType(ECC_WorldDynamic);
    CollisionBox->SetCollisionResponseToAllChannels(ECR_Block);
    CollisionBox->SetGenerateOverlapEvents(false);

    // The mesh is visual only, even if its asset contains collision.
    VisualMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    VisualMesh->SetGenerateOverlapEvents(false);
}

bool AExhibitMovingPlatform::ValidateConfiguration(
    FString& OutReason) const
{
    if (!CollisionBox || !VisualMesh
        || GetRootComponent() != CollisionBox.Get()
        || VisualMesh->GetAttachParent() != CollisionBox.Get())
    {
        OutReason = TEXT("Unexpected component hierarchy.");
        return false;
    }

    if (CollisionBox->GetAttachParent() != nullptr)
    {
        OutReason = TEXT("Root must not be attached to a parent.");
        return false;
    }

    if (CollisionBox->GetMobility() != EComponentMobility::Movable
        || VisualMesh->GetMobility() != EComponentMobility::Movable)
    {
        OutReason = TEXT("Root and visual must be Movable.");
        return false;
    }

    if (CollisionBox->IsSimulatingPhysics()
        || VisualMesh->IsSimulatingPhysics())
    {
        OutReason = TEXT("Physics simulation is not supported.");
        return false;
    }

    const FVector ActorScale = GetActorScale3D();
    if (!IsFiniteVector(ActorScale)
        || !ActorScale.Equals(FVector::OneVector, 0.001))
    {
        OutReason = TEXT("Actor scale must be (1,1,1).");
        return false;
    }

    const FVector Extent = CollisionBox->GetUnscaledBoxExtent();
    if (!IsFiniteVector(Extent)
        || Extent.X <= 0.0 || Extent.Y <= 0.0 || Extent.Z <= 0.0)
    {
        OutReason = TEXT("Box half extents must be positive and finite.");
        return false;
    }

    if (!IsFiniteVector(TravelOffsetWorldCm))
    {
        OutReason = TEXT("Travel offset must be finite.");
        return false;
    }

    const double DistanceCm = TravelOffsetWorldCm.Size();
    if (!FMath::IsFinite(DistanceCm)
        || DistanceCm < 1.0 || DistanceCm > 2000.0)
    {
        OutReason = TEXT("Travel distance must be within [1,2000] cm.");
        return false;
    }

    if (!FMath::IsFinite(TravelDurationSeconds)
        || TravelDurationSeconds < 0.1f
        || TravelDurationSeconds > 120.0f)
    {
        OutReason = TEXT("Duration must be within [0.1,120] seconds.");
        return false;
    }

    const FVector CandidateStart = GetActorLocation();
    const FVector CandidateEnd =
        CandidateStart + TravelOffsetWorldCm;

    if (!IsFiniteVector(CandidateStart)
        || !IsFiniteVector(CandidateEnd))
    {
        OutReason = TEXT("Start and end must be finite.");
        return false;
    }

    return true;
}

void AExhibitMovingPlatform::StopInvalid(const FString& Reason)
{
    State = EExhibitPlatformState::Invalid;
    SetActorTickEnabled(false);

    UE_LOG(LogExhibitPlatform, Error, TEXT("%s INVALID: %s"),
        *GetName(), *Reason);
}

void AExhibitMovingPlatform::BeginPlay()
{
    Super::BeginPlay();

    FString Reason;
    if (!ValidateConfiguration(Reason))
    {
        StopInvalid(Reason);
        return;
    }

    // Reapply the native collision policy after Blueprint defaults.
    ApplyCollisionContract();

    StartWorld = GetActorLocation();
    EndWorld = StartWorld + TravelOffsetWorldCm;
    ActiveDurationSeconds =
        static_cast<double>(TravelDurationSeconds);
    ElapsedAcceptedSeconds = 0.0;

    State = EExhibitPlatformState::Ready;
    SetActorTickEnabled(false);

    UE_LOG(LogExhibitPlatform, Log,
        TEXT("%s READY A=%s B=%s T=%.3f"),
        *GetName(), *StartWorld.ToString(), *EndWorld.ToString(),
        ActiveDurationSeconds);

    if (bAutoStart)
    {
        ResumeTravel();
    }
}

bool AExhibitMovingPlatform::ResumeTravel()
{
    if (State != EExhibitPlatformState::Ready
        && State != EExhibitPlatformState::Paused)
    {
        return false;
    }

    State = EExhibitPlatformState::Moving;
    SetActorTickEnabled(true);
    return true;
}

bool AExhibitMovingPlatform::PauseTravel()
{
    if (State != EExhibitPlatformState::Moving)
    {
        return false;
    }

    State = EExhibitPlatformState::Paused;
    SetActorTickEnabled(false);
    return true;
}

void AExhibitMovingPlatform::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);

    if (State != EExhibitPlatformState::Moving)
    {
        return;
    }

    if (!FMath::IsFinite(DeltaSeconds))
    {
        StopInvalid(TEXT("DeltaSeconds must be finite."));
        return;
    }

    if (DeltaSeconds <= 0.0f)
    {
        return;
    }

    const double NextElapsed = FMath::Min(
        ElapsedAcceptedSeconds + static_cast<double>(DeltaSeconds),
        ActiveDurationSeconds);

    const double Alpha = FMath::Clamp(
        NextElapsed / ActiveDurationSeconds, 0.0, 1.0);

    const FVector TargetWorld =
        FMath::Lerp(StartWorld, EndWorld, Alpha);

    FHitResult Hit;
    SetActorLocation(TargetWorld, true, &Hit, ETeleportType::None);

    if (Hit.bBlockingHit || Hit.bStartPenetrating)
    {
        // There may have been partial movement before the stop.
        // Do not label the candidate time as an accepted full step.
        State = EExhibitPlatformState::Blocked;
        SetActorTickEnabled(false);

        UE_LOG(LogExhibitPlatform, Warning,
            TEXT("%s BLOCKED other=%s actual=%s"),
            *GetName(), *GetNameSafe(Hit.GetActor()),
            *GetActorLocation().ToString());
        return;
    }

    // Detect an unexpected failed move instead of announcing arrival.
    if (!GetActorLocation().Equals(TargetWorld, 0.1))
    {
        StopInvalid(TEXT("Actual location differs from target."));
        return;
    }

    ElapsedAcceptedSeconds = NextElapsed;

    if (ElapsedAcceptedSeconds >= ActiveDurationSeconds)
    {
        State = EExhibitPlatformState::Arrived;
        SetActorTickEnabled(false);

        UE_LOG(LogExhibitPlatform, Log,
            TEXT("%s ARRIVED actual=%s"),
            *GetName(), *GetActorLocation().ToString());
    }
}
```

### 6.1. Constructor và BeginPlay

Constructor tạo component/defaults, không chốt vị trí chuyến của một instance. BeginPlay kiểm tra, lấy A từ vị trí đã đặt, tính B và snapshot duration. Thay cấu hình lúc Play không phải API retarget đang được hỗ trợ; bắt đầu phiên mới để áp dụng chuyến mới.

### 6.2. QueryOnly được dùng có chủ đích

Root được chuyển bằng code và có hình học tham gia truy vấn; nó không mô phỏng vật lý. Visual không tham gia collision dù asset của visual có simple collision.

Mẫu đặt object type của root là WorldDynamic và block các channel có sẵn. Vật thử phải có query collision và phản hồi chặn tương ứng. Không thể nhìn thấy một bức tường rồi mặc định nó có cấu hình collision đúng.

`QueryOnly` khác `PhysicsOnly` và khác “không có collision”. Bảng phân loại của Epic nằm trong [Collision Response Reference UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6). Đây không phải cam kết rằng bệ sẽ truyền lực hoặc mang mọi rigid body.

Chính sách collision được áp dụng lại trong `BeginPlay`: sửa profile root hoặc bật collision visual trong defaults không phải cách mở rộng được chấp nhận của lớp này. Nếu cần bộ luật khác, sửa thiết kế lớp có chủ đích, thay vì trông cậy một override sẽ thắng mã nền.

### 6.3. Sweep và bool trả về không phải hai tên của “đến đích”

`SetActorLocation` với sweep kiểm tra root, không sweep độc lập tất cả component con. Khi bị chặn, bệ có thể đã đi một phần của bước rồi dừng. Không dùng riêng bool trả về của hàm để khẳng định đã đạt `TargetWorld`.

Mẫu kiểm tra `FHitResult` trước, rồi kiểm tra actual location với dung sai 0,1 cm khi không có blocking hit. Nếu hit, state là `Blocked` kể cả đích rất gần. Không tự đẩy tiếp hay chuyển thành `Arrived`.

Hợp đồng root-only sweep được mô tả trong [AActor::SetActorLocation, API Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/SetActorLocation?application_version=5.5). Trang API tham chiếu này đang chọn bản 5.5; các trang nền tảng của bài chọn 5.6. Khi thực hành trên 5.6, đối chiếu chữ ký trong `GameFramework/Actor.h` của bản engine đang dùng, không suy ra rằng bài đã build xác nhận binary 5.6.

### 6.4. Đồng hồ khi bị chặn

`ElapsedAcceptedSeconds` chỉ cập nhật sau một bước không bị chặn và đến vị trí mục tiêu trong dung sai. Khi có partial movement, biến vẫn là thời gian của mẫu được chấp nhận **trước bước hit**, không phải thời gian tương đương chính xác của vị trí dừng.

Đó là lý do biến không được xuất như “tiến độ thực” để UI suy ra phần trăm khi `Blocked`. Trong trường hợp này dùng `GetActorLocation` và trạng thái làm dữ liệu quan sát. Không resume từ `Blocked` nên không dùng thời gian cũ để tiếp tục nội suy.

Một sản phẩm cần tiến độ theo khoảng cách thực phải bổ sung phép chiếu vị trí lên đoạn AB cùng hợp đồng xử lý lệch đường, chứ không chỉ đổi nhãn của biến thời gian.

### 6.5. Tick đúng lúc cần thiết

`bCanEverTick` cho phép Actor có khả năng Tick. `bStartWithTickEnabled = false` khiến nó chưa cần chạy thuật toán lúc vừa tạo. Resume bật Tick; pause và các trạng thái cuối tắt Tick.

Mẫu chọn `TG_PrePhysics` cho chuyển động root trước pha mô phỏng vật lý. Lựa chọn này không tự giải quyết phụ thuộc thứ tự với CharacterMovement, hệ camera hoặc mọi component khác. Xem cách bật/tắt và nhóm cập nhật trong [Actor Ticking UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6).

Chưa có số đo để nói mẫu “nhanh hơn bao nhiêu phần trăm”. Lợi ích có thể kiểm tra ở đây là bệ pause hoặc đã đến đích không cần chạy phép nội suy mỗi frame.

## 7. Sản phẩm mẫu: bệ triển lãm ảo từ C++ tới Blueprint

Sản phẩm hoàn chỉnh của ca này gồm cặp `ExhibitMovingPlatform.h/.cpp` nguyên vẹn ở mục 5–6, Blueprint con `BP_ExhibitPlatform_Short` và level `L_ExhibitPlatformLab` cấu hình bên dưới. Đầu vào baseline là A `(200,100,50)` cm, offset world `(300,0,0)` cm, duration `2` giây, auto start bật và hành lang query collision trống. Đầu ra kỳ vọng là một chuyến tới B `(500,100,50)` cm rồi `Arrived`; các nhánh lỗi dừng rõ ràng thay vì cố hoàn tất chuyến. Đây là đặc tả và bộ mã để thực hành, chưa phải asset hoặc bản build đã được tạo trong Unreal.

### 7.1. Đưa lớp C++ vào dự án thực hành

Tạo Actor `ExhibitMovingPlatform` bằng công cụ C++ của Unreal, dùng tên/macro đúng module rồi thêm hai file. Build Editor target của dự án; chỉ tiếp tục sau khi **bạn quan sát build thành công**. Ghi engine, target và lỗi đầu tiên nếu có.

Không sửa generated code. Với reflected header/cây subobject thay đổi mà editor giữ trạng thái cũ, đóng editor và build lại theo quy trình dự án. Đừng xóa Intermediate/Binaries theo phản xạ khi chưa đọc lỗi UHT/C++.

### 7.2. Tạo BP_ExhibitPlatform_Short

Từ lớp C++ đã được editor nhận diện, tạo Blueprint con tên `BP_ExhibitPlatform_Short`. Vị trí gợi ý:

```text
Content/Exhibit/Platforms/BP_ExhibitPlatform_Short
```

Đây là đường dẫn asset gợi ý trong dự án học, không yêu cầu sửa thư mục engine.

Trong Blueprint con:

1. Chọn component kế thừa `VisualMesh` và gán một static mesh bệ.
2. Giữ Actor scale bằng một. Nếu mesh cần chỉnh kích thước, chỉnh relative scale của **visual**, không scale cả Actor.
3. Với asset cube đã xác nhận có kích thước cơ sở `100 × 100 × 100` cm, relative scale `(2, 2, 0.2)` cho hình hộp `200 × 200 × 20` cm. Nếu asset không có kích thước đó, tính lại từ bounds thực của asset.
4. Giữ visual relative location ở `(0, 0, 0)` để tâm visual khớp tâm box trong ca cơ bản.
5. Xác nhận box half extent `(100, 100, 10)`, không nhầm với kích thước đầy đủ.
6. Đặt `TravelOffsetWorldCm = (300, 0, 0)`, duration `2` giây, auto start bật.
7. Không bật Simulate Physics cho root, visual hoặc trang trí.
8. Không thêm Timeline hay Event Tick để di chuyển bệ.
9. Compile Blueprint và Save asset; ghi nhận kết quả thực tế.

Visual scale có thể khác một vì nó chỉ sửa hình thức. Nó không làm box root lớn theo. Khi cần sửa footprint va chạm, chỉnh box extent có chủ đích rồi kiểm tra lại hai hình học.

### 7.3. Đặt instance và mốc quan sát

Tạo level thử `L_ExhibitPlatformLab`, đặt instance tại:

```text
World location = (200, 100, 50) cm
World rotation = (0, 0, 0) deg cho ca đầu
Actor scale = (1, 1, 1)
```

Đặt hai marker **riêng trong level** tại A và B. Marker là công cụ quan sát, không phải parent của bệ, không có collision và không di chuyển cùng bệ.

Giữ khoảng trống đủ cho toàn bộ box đi qua. Với half extent X = 100, khi tâm bệ đến X = 500, mép trước ở X = 600. Kiểm tra đường của toàn hình hộp, không chỉ đường đi của tâm.

Vật trưng bày có thể là một component trang trí NoCollision gắn dưới visual. Nó đi cùng bệ bằng attachment và không mô phỏng physics. Điều này **không** chứng minh một Actor vật lý đặt rời trên mặt bệ sẽ được mang theo.

### 7.4. Tạo biến thể mà không sao chép graph

Tạo Blueprint con khác từ cùng lớp C++ hoặc một lớp Blueprint thiết kế chung:

| Biến thể độc lập | Offset world (cm) | Duration (s) | Tốc độ lý tưởng |
|---|---:|---:|---:|
| Short | (300, 0, 0) | 2 | 150 cm/s |
| Side | (0, 400, 0) | 4 | 100 cm/s |
| Diagonal | (300, 400, 0) | 5 | 100 cm/s |

Mỗi biến thể có A riêng theo vị trí đặt. Ba hàng là ba ca độc lập, không cộng offset của chúng thành một chuyến.

Dấu hiệu thiết kế đúng là Event Graph của biến thể không chứa một bản sao thuật toán. Người thiết kế thay được mesh/material/thời lượng trong phạm vi cho phép mà C++ vẫn là nơi duy nhất quyết định vị trí root.

### 7.5. Phân tích lựa chọn thiết kế

| Lựa chọn | Vì sao chọn trong ca triển lãm | Đánh đổi hoặc hướng mở rộng phải thiết kế lại |
|---|---|---|
| Một thuật toán C++ cho mọi Blueprint con | Sửa nội suy hoặc validation một nơi; người thiết kế chỉ cấu hình biến thể | Không thêm Timeline ghi vị trí để tạo hiệu ứng riêng; hiệu ứng nên chỉ đọc state |
| Snapshot A, B, T ở BeginPlay | Mỗi instance giữ mốc đặt trong level và resume không đổi đích giữa chuyến | Retarget hoặc đổi duration runtime cần API và quy tắc tính lại tiến độ riêng |
| Box root QueryOnly, visual NoCollision | Hình học được sweep xác định rõ, không phụ thuộc collision asset trang trí | Visual nhô ngoài box không có bảo đảm va chạm; đổi mesh phải rà bounds và extent |
| `Blocked` là trạng thái cuối | Sau partial movement, không giả thời gian đã chấp nhận là tiến độ thực; không ép xuyên vật | Muốn phục hồi cần đo vị trí, kiểm tra lại hành lang và chính sách resume mới |
| Một chuyến A → B, không replication | Tách bài toán lớp nền/Blueprint khỏi đảo chiều, moving base và authority | Không suy rộng kết quả baseline thành bệ chở Character hay tính đúng multiplayer |

Bốn quyết định đầu liên kết trực tiếp với ca kiểm thử: thay mesh kiểm tra lại hình học; pause kiểm tra snapshot; vật chặn kiểm tra terminal; đổi tham số kiểm tra đúng override. Cột đánh đổi giúp người đọc biết lúc nào cần đổi hợp đồng thay vì vá bằng checkbox.

### 7.6. Hồ sơ bàn giao và cổng dừng của ca mẫu

Hồ sơ dưới đây là **mẫu đề xuất chưa chạy**, không phải log engine. Nó giữ inputs, expected và observed ở các trường tách biệt; `null` nghĩa là chưa có bằng chứng, không phải tọa độ bằng không. Người thực hành chỉ điền engine patch/build và observed sau khi có kết quả của đúng cấu hình.

```json
{
  "caseId": "C01",
  "engine": {
    "targetVersion": "5.6",
    "observedPatchBuild": null
  },
  "artifact": {
    "module": "ExhibitMotion",
    "nativeClass": "AExhibitMovingPlatform",
    "blueprint": "BP_ExhibitPlatform_Short",
    "level": "L_ExhibitPlatformLab"
  },
  "inputs": {
    "startWorldCm": [200, 100, 50],
    "offsetWorldCm": [300, 0, 0],
    "durationSeconds": 2,
    "autoStart": true,
    "actorScale": [1, 1, 1],
    "boxHalfExtentCm": [100, 100, 10],
    "queryPathClear": true
  },
  "expected": {
    "endWorldCm": [500, 100, 50],
    "terminalState": "Arrived",
    "actorTickEnabledAtEnd": false
  },
  "evidence": {
    "buildUht": "NOT RUN",
    "blueprintCompile": "NOT RUN",
    "runtime": "NOT RUN",
    "observed": null
  }
}
```

`queryPathClear` là điều kiện phải kiểm tra cho C01, không phải kết luận đã kiểm tra. Khi lập hồ sơ C05, dùng case ID và cấu hình tường riêng, expected là `Blocked`, không sao chép expected `Arrived` của C01.

| Given — đầu vào/điều kiện | When — hành động | Then — tiêu chí kỳ vọng và cổng dừng |
|---|---|---|
| Baseline hợp lệ, hành lang trống, lớp/Blueprint đã compile thành công trong môi trường thực | Chạy một phiên mới tới cuối chuyến | Bằng chứng phải cho thấy actual gần B trong dung sai mã, state Arrived và Tick tắt; chưa chạy thì không đánh PASS |
| Moving và chỉ native ghi root transform | Pause, chờ, rồi Resume được chấp nhận | Vị trí giữ trong pause, A/B giữ nguyên; tính alpha bằng thời gian chủ động, không gồm khoảng pause |
| Một tường query block cắt vùng quét, A không lồng vào tường | Sweep tiến vào vùng bị chặn | Blocked, Tick tắt, ghi hit và actual; dời tường đi không làm tự resume |
| Duration hoặc cấu trúc không hợp lệ | Bắt đầu phiên thử riêng | Invalid và log lý do; dừng ca, sửa dữ liệu/cấu trúc rồi mở phiên mới |
| Build/UHT hoặc Blueprint compile thất bại | Đến cổng tương ứng trước PIE | Dừng ở cổng đang lỗi, lưu lỗi đầu tiên; không điền kết quả runtime thay cho một lớp chưa build được |

Nhánh lỗi không bị “sửa” bằng teleport, tắt collision hoặc bật physics. Mục 8 hướng dẫn ca pause, mục 9 mở rộng ma trận minh chứng; cả hai dùng đúng lớp nền này chứ không tạo thuật toán chuyển động thứ hai.

## 8. Điều khiển pause/resume từ Blueprint một cách có kiểm soát

Ca baseline không cần Level Blueprint. Để thực hành lệnh, tạo một ca riêng với một reference rõ ràng tới instance bệ.

Luồng gợi ý trong Level Blueprint của level thử:

```text
Event BeginPlay
  → Delay 0.5 s
  → Is Valid(reference cua be)?
  → Kiem tra State == Moving
  → Pause Travel
  → Ghi bool tra ve va world location
  → Delay 1.0 s
  → Is Valid(reference)?
  → Kiem tra State == Paused
  → Ghi world location lan hai
  → Resume Travel
  → Ghi bool tra ve
```

Các lệnh delay được thực thi theo cập nhật của world, không phải đồng hồ đo chính xác ngoài đời. Nếu cần so sánh số học, ghi **thời điểm thực tế lệnh được xử lý**, không tự giả định pause rơi đúng 0,500000 giây.

Không gọi `ResumeTravel` trong Event BeginPlay của chính Blueprint con rồi cho rằng state đã sẵn sàng. Mẫu native gọi `Super::BeginPlay()` trước khi chuẩn bị chuyến; thứ tự đó có thể đưa event Blueprint vào lúc state còn `Uninitialized`. Dùng `bAutoStart` cho ca tự chạy hoặc gửi lệnh từ tác nhân khác sau khi state là `Ready`.

Nếu Blueprint con có Event BeginPlay cho việc trang trí, không cho nó thay root transform, phá hierarchy hoặc bật physics. Điều đó vi phạm đầu vào mà lớp đang kiểm tra.

### 8.1. Kỳ vọng của ca pause

Với ca cơ bản, nếu một lệnh pause **thực sự** được xử lý sau đúng 0,5 giây đang chạy:

- `alpha = 0,25`.
- Tâm bệ kỳ vọng `(275, 100, 50)` cm.
- Trong một giây pause, vị trí không đổi nếu không có hệ khác ghi transform.
- Resume giữ hai mốc cũ và phần thời gian đã tích lũy; không chụp lại A.
- Bệ còn cần khoảng 1,5 giây đang chạy để tới B trong hành lang trống.
- Thời gian world của toàn ca tăng thêm thời gian pause; thời gian chủ động của chuyến vẫn là 2 giây.

Không dùng số frame để tính thời gian pause. Không dùng world elapsed time trực tiếp làm alpha nếu mục đích là loại trừ khoảng pause.

## 9. Kế hoạch kiểm thử và bằng chứng đầu ra

### 9.1. Bảng tọa độ kỳ vọng cho ca không có vật chặn

Giữ nguyên dữ liệu `A=(200,100,50)`, `D=(300,0,0)`, `T=2`. Các hàng dưới là mẫu **tính theo thời gian đang chạy**, không phải cam kết có một frame trùng chính xác từng mốc.

| Thời gian chủ động e (s) | Alpha lý thuyết | Tọa độ tâm kỳ vọng (cm) | Trạng thái kỳ vọng |
|---:|---:|---|---|
| 0 | 0 | (200, 100, 50) | Ready hoặc vừa Moving |
| 0,5 | 0,25 | (275, 100, 50) | Moving |
| 1 | 0,5 | (350, 100, 50) | Moving |
| 1,5 | 0,75 | (425, 100, 50) | Moving |
| 2 | 1 | (500, 100, 50) | Arrived sau bước cập nhật cuối |
| 2,8 | 1 | (500, 100, 50) | Arrived, không tự quay về |

Nếu frame cuối bắt đầu với `e=1,98` và `dt=0,05`:

```text
eNext = min(1,98 + 0,05; 2) = 2
alpha = 1
Ptarget = B = (500,100,50)
```

Không có overshoot tới `X=504,5`. Một frame dài có thể làm vị trí nhìn nhảy xa hơn, nhưng thời gian vẫn được chặn ở T. Mẫu không chia nhỏ bước để tăng độ mượt hình ảnh hay giải mọi tương tác với vật thể động.

### 9.2. Ma trận ca độc lập

Mỗi ca bắt đầu từ một phiên Play mới trừ ca pause/resume vốn kiểm tra cùng một chuyến.

| Mã | Thiết lập | Kết quả cần tìm | Không được kết luận |
|---|---|---|---|
| C01 | Baseline, đường trống | A/B đúng, Arrived ở B, Tick tắt | Đã hỗ trợ multiplayer |
| C02 | Auto start tắt | Ready, không tự đi; Resume một lần được chấp nhận | Mã không có khả năng Tick |
| C03 | Pause giữa chuyến rồi resume | Vị trí giữ trong pause; đích không đổi | Thời điểm Delay chính xác tuyệt đối |
| C04 | Xoay yaw 90°, giữ D theo X | Đích vẫn lệch theo world X | Offset đang là local |
| C05 | Tường cố định có query block chắn đường | Blocked; không xuyên tường, không tự thử tiếp | Tọa độ dừng bằng đúng một số đã đoán |
| C06 | Duration sai, ví dụ dữ liệu native = 0 | Invalid trước khi nội suy, log lý do | Editor chắc chắn cho gõ 0 qua UI clamp |
| C07 | Offset = (0,0,0) | Invalid, không có chuyến giả | Mọi bệ đứng yên đều là lỗi engine |
| C08 | Actor scale = (2,1,1) | Invalid; không di chuyển | Visual relative scale bị cấm |
| C09 | Visual không được gán mesh | Root vẫn có thể đi; hình ảnh thiếu | Không nhìn thấy đồng nghĩa không có Actor |
| C10 | Bật simulate physics ở component trước Play | Invalid theo validation | Mẫu là hệ nâng rigid body |

C06 có thể kiểm tra bằng một biến thể mã thử riêng do người học chủ động tạo rồi build, hoặc kiểm tra đường validation bằng test harness phù hợp. Không hướng dẫn vượt qua editor clamp để “chứng minh” dữ liệu sai đã xảy ra trong phiên chưa chạy.

### 9.3. Thiết lập vật chặn không gây hiểu nhầm

Trong ca C05:

1. Dùng một box tường riêng, đứng yên, có query collision và phản hồi block với WorldDynamic.
2. Đặt nó chắn hành lang ở phía trước A, không chồng vào box của bệ lúc bắt đầu.
3. Bề mặt tường phải cắt vùng quét của bệ. Vật chỉ gần đường đi nhưng nằm ngoài footprint không phải vật chặn.
4. Quan sát log `BLOCKED` và world location thực tế.
5. Sau khi bệ dừng, dời tường đi trong một thử nghiệm tương tác riêng không làm bệ tự resume. Đây là chính sách terminal đã thiết kế, không phải lỗi mất Tick.

Không cố ấn bệ xuyên tường bằng một lệnh teleport “để test tiếp”. Kết thúc phiên, chỉnh level và bắt đầu ca sạch.

Nếu box bắt đầu trong vật chặn, `bStartPenetrating` có thể xuất hiện khi move. Mẫu chuyển `Blocked` thay vì triển khai thuật toán thoát lồng. Vì vậy việc đảm bảo vùng A trống là điều kiện setup, không phải một tính năng đã giải.

### 9.4. Hồ sơ minh chứng

Mỗi ca ghi engine patch/build, module/class, Blueprint, level/instance, transform ban đầu, offset cm, duration s, auto start, box extent và visual bounds. Ghi expected riêng với observed; observed là **NOT RUN** nếu chưa chạy.

Lưu bằng chứng build/UHT, Blueprint compile và runtime riêng biệt. Log mẫu bên dưới chỉ mô tả định dạng, không phải kết quả đã chạy:

```text
<instance> READY A=<vector> B=<vector> T=<seconds>
<instance> ARRIVED actual=<vector>
<instance> BLOCKED other=<actor> actual=<vector>
<instance> INVALID: <reason>
```

Tên instance có thể khác giữa phiên. Tính đúng tọa độ trên giấy không cho phép ghi PASS runtime; ảnh/video phải gắn với đúng case ID và cấu hình.

### 9.5. Tiêu chí chấp nhận của sản phẩm học tập

- Header/source có thể được người học build trong module đúng mà không sửa generated code.
- Blueprint con hiện tham số cấu hình có nghĩa rõ và không chứa thuật toán chuyển động thứ hai.
- Baseline chốt hai mốc theo instance, không quay về origin.
- Endpoint được chặn ở T; không vượt đích chỉ do frame cuối dài.
- Pause/resume loại trừ khoảng pause khỏi thời gian đang chạy.
- Collision root và visual được kiểm tra riêng.
- Ca vật chặn dừng terminal, không xuyên vật bằng lệnh bù.
- Ca dữ liệu sai dừng trước khi chia cho duration.
- Báo cáo không tuyên bố đã kiểm chứng rider, mạng hoặc physics ngoài phạm vi.

## 10. Lỗi thường gặp và cách sửa

| Triệu chứng | Nguyên nhân | Hậu quả | Cách sửa |
|---|---|---|---|
| Bệ chạy quanh origin | Chốt A trong constructor/hard-code 0 | Sai điểm đầu từng instance | Lấy A trong BeginPlay |
| Gần đích càng chậm | Lerp từ vị trí hiện tại với alpha cố định | Không đúng duration | Lerp hai mốc cố định theo đồng hồ |
| Đổi FPS đổi tốc độ | Cộng độ dời mỗi frame | Phụ thuộc số frame | Tích lũy DeltaSeconds |
| Vượt marker ở frame cuối | Không clamp thời gian | Sai endpoint | Chặn eNext ở T |
| Mesh xuyên tường | Collider chỉ ở mesh con hoặc tường không query block | Sweep không xét hình như đã tưởng | Dùng box root và kiểm tra response hai bên |
| Bệ dừng trước marker | Blocking hit | Tưởng nhầm lỗi Lerp | Xem log BLOCKED và actor cản |
| Bệ rung/lệch đường | Timeline, Sequencer hoặc physics cùng ghi | Nhiều writer tranh transform | Giữ native movement là writer duy nhất |
| Đổi default mà instance không đổi | Override còn tồn tại | Dùng cấu hình khác dự kiến | Kiểm tra đúng field của instance |

Đừng bật collision visual hoặc physics để chữa mọi lỗi. Những thay đổi đó sửa hợp đồng hình học/quyền sở hữu, có thể làm kết quả khó đọc hơn. Getter trả vector 0 khi state chưa sẵn sàng cũng không chứng minh mốc đã bị mất; kiểm tra thời điểm gọi.

## 11. Giới hạn khi chuyển sang gameplay thật

### 11.1. Rider không phải vật trang trí attachment

Mô hình NoCollision gắn trong cây bệ đi theo transform. Điều đó không chứng minh Character đứng/nhảy đúng trên moving base, Pawn tùy biến không trượt, hoặc rigid body rời được mang theo.

Muốn bệ chở nhân vật, cần yêu cầu và ca kiểm tra standing, jumping, rời bệ, trần thấp, mép bệ và tick order. Không attach root Character vào bệ chỉ để che trượt rồi tuyên bố đã giải quyết.

### 11.2. Replication chưa được cài

Mẫu để `bReplicates=false`. Reflection không tự truyền state hoặc vị trí. Hai cửa sổ Play với hai đồng hồ độc lập không phải bằng chứng đồng bộ.

Phiên bản mạng cần chọn authority, dữ liệu replicate, cách client thể hiện, late join và chính sách pause/block. Không chỉ bật checkbox rồi để server/client cùng ghi transform. Tham khảo [Networking Overview UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/networking-overview-for-unreal-engine?application_version=5.6).

### 11.3. Frame dài và trình bày

Sweep không phải mô phỏng liên tục hoàn hảo của mọi vật cản động. Mẫu không xoay, rẽ hoặc substep. Nếu thêm vòng lặp, dt lớn có thể vượt nhiều điểm đảo chiều; một sweep từ đầu đến cuối frame không kiểm tra toàn bộ quỹ đạo gấp khúc.

Material, Niagara hay nhãn trạng thái nên đọc dữ liệu, không di chuyển root. Tắt Actor Tick cũng ảnh hưởng Event Tick được thêm trên Actor; phần trình bày cần cập nhật khi pause nên có vòng đời riêng phù hợp.

## 12. Bài thực hành

Mỗi bài tập có dữ liệu riêng. Không lấy endpoint hay thời gian đã dùng của bài trước để cộng dồn.

### Bài tập 1: Tính tọa độ và phân biệt world/local

Dữ liệu:

```text
A = (1000, -200, 80) cm
D = (0, 600, 0) cm
T = 3 s
Actor yaw = 90 deg
Khong pause, khong vat chan
```

Yêu cầu:

1. Tính B.
2. Tính vị trí tại `e = 0,75` giây và `e = 2,25` giây.
3. Tính tốc độ theo cm/s và m/s.
4. Giải thích yaw có đổi hướng offset trong mẫu hay không.
5. Nêu hai ảnh hoặc dữ liệu cần ghi để so sánh lý thuyết với runtime, không ghi PASS trước khi chạy.

### Bài tập 2: Pause không đổi mốc

Dữ liệu độc lập:

```text
A = (0, 0, 100) cm
D = (400, 0, 0) cm
T = 4 s
Pause thuc su duoc xu ly tai e = 1,5 s
Khoang pause = 2 s theo dong ho world
Sau do ResumeTravel
Khong co writer khac va khong co vat chan
```

Yêu cầu:

1. Tính vị trí lúc pause.
2. Tính vị trí một giây world sau lúc pause.
3. Tính thời gian đang chạy còn lại.
4. Tính thời gian world lý tưởng từ lúc bắt đầu chuyến đến Arrived.
5. Nêu state và bool trả về cho chuỗi `Pause → Pause → Resume` khi bắt đầu chuỗi ở Moving.

### Bài tập 3: Từ yêu cầu thiết kế sang tham số Blueprint

Dữ liệu độc lập:

```text
Be can di theo duong cheo D = (300, 400, 0) cm
Toc do yeu cau tren doan thang = 125 cm/s
Mesh da xac nhan bounds goc = (100,100,100) cm
Hinh be mong muon = (240,160,20) cm
Actor scale phai bang (1,1,1)
```

Yêu cầu:

1. Tính duration cần nhập.
2. Tính visual relative scale nếu dùng đúng mesh có bounds đã nêu.
3. Tính box half extent phù hợp cho ca hình hộp tâm khớp.
4. Chọn specifier cho duration và giải thích tại sao không cần Blueprint setter trong mẫu.
5. Nêu phần nào phải được kiểm tra lại nếu thay sang một mesh khác bounds.

### Bài tập 4: Đọc một báo cáo lỗi va chạm

Một bạn báo cáo:

```text
Root la SceneComponent khong co hinh hoc.
Mesh con co collision BlockAll.
Tick goi SetActorLocation voi bSweep=true.
Mesh dai 400 cm, root khong co box.
Da thay mesh di xuyen mot buc tuong nhin thay.
Ban ay danh dau "Engine sweep hong".
```

Yêu cầu:

1. Chỉ ra vì sao kết luận chưa được chứng minh.
2. Đề xuất cây component phù hợp với hợp đồng của bài.
3. Nêu ba cấu hình phải quan sát ở tường/bệ.
4. Nêu bằng chứng runtime cần ghi.
5. Giải thích vì sao sửa root không tự chứng minh bệ chở Character đúng.

### Bài tập 5: Validation và frame cuối

Mỗi hàng sau là một ca **riêng**, các dữ liệu không ghi giữ mặc định hợp lệ.

| Ca | Giá trị thay đổi |
|---|---|
| V1 | Duration = 0 |
| V2 | Offset = (0, 0, 0) |
| V3 | Offset = (0, 2000, 0), duration = 120 |
| V4 | Actor scale = (1, 2, 1) |
| V5 | e = 1,97 s, dt = 0,08 s, T = 2 s, đường trống |

Yêu cầu:

1. Phân loại Invalid/hợp lệ cho V1–V4 và nêu lý do.
2. Tính eNext và alpha của V5.
3. Giải thích tại sao UI clamp không thay thế validation.
4. Với một bước sweep bị chặn giữa đường, có được dùng `ElapsedAcceptedSeconds / T` làm phần trăm vị trí thực không? Vì sao?
5. Mọi ca chưa chạy phải ghi observed thế nào?

## 13. Câu hỏi tự kiểm tra

1. Vì sao constructor không phải nơi chốt vị trí A của chuyến?
2. `EditAnywhere` và `BlueprintReadOnly` có mâu thuẫn nhau không?
3. Vì sao một mesh có collision asset nhưng trong mẫu vẫn được đặt NoCollision?
4. Chức năng khác nhau của `bCanEverTick` và `SetActorTickEnabled` là gì?
5. Nếu bool của `SetActorLocation` là true, có thể bỏ kiểm tra hit và actual location không?
6. Khi người thiết kế sửa duration sau BeginPlay, snapshot đang chạy có tự đổi không?
7. Vì sao `Blocked` không cho gọi resume trong mẫu?
8. Có `UPROPERTY` và chạy đúng ở hai cửa sổ Play có đủ chứng minh replication không?
9. Dữ liệu của bài tập pause là thời gian đang chạy hay thời gian world, và vì sao cần phân biệt?
10. Việc mô hình trang trí attachment đi theo bệ chứng minh được điều gì, chưa chứng minh được điều gì?

## 14. Đáp án và hướng dẫn tự đối chiếu

<details>
<summary>Đáp án các bài tập độc lập</summary>

### Bài tập 1

1. `B = A + D = (1000, 400, 80)` cm.
2. Tại `e=0,75`: `alpha=0,25`, vị trí `(1000,-50,80)`. Tại `e=2,25`: `alpha=0,75`, vị trí `(1000,250,80)`.
3. Độ dài đường là 600 cm, tốc độ `600/3=200` cm/s = 2 m/s.
4. Offset là world-space nên yaw 90° không đổi vector D. Mesh và box có thể xoay về hình thức, nhưng endpoint vẫn theo world Y như đã nhập.
5. Ghi transform/configuration của đúng instance trước Play; ghi world location và thời gian chủ động quan sát được trong phiên. Nếu không bắt đúng mốc lý thuyết, tính kỳ vọng theo thời gian mẫu thật. Quan sát thực tế vẫn phải để NOT RUN nếu chưa chạy.

### Bài tập 2

1. Tốc độ 100 cm/s; tại 1,5 giây bệ ở `(150,0,100)` cm.
2. Một giây sau trong pause, vẫn `(150,0,100)` nếu không có writer khác.
3. Còn `4-1,5=2,5` giây đang chạy.
4. World time lý tưởng là `4+2=6` giây. Runtime có độ hạt frame/lịch xử lý, nên không tự ghi một phép đo đúng tuyệt đối 6,000000 giây.
5. Pause thứ nhất được chấp nhận, `true`, state Paused. Pause thứ hai `false`, vẫn Paused. Resume `true`, state Moving. Hai mốc không thay đổi.

### Bài tập 3

1. `|D| = sqrt(300²+400²)=500` cm. Duration `500/125=4` giây.
2. Visual relative scale `(2,4; 1,6; 0,2)` theo ký hiệu thập phân Việt, tức trong editor nhập vector `(2.4, 1.6, 0.2)`.
3. Box half extent `(120,80,10)` cm, Actor scale bằng một, tâm visual khớp box.
4. Dùng `EditAnywhere, BlueprintReadOnly`: sửa được trong Details của child/instance nhưng graph chỉ đọc. Runtime API mẫu chỉ pause/resume, không hỗ trợ retime nên không cần setter duration.
5. Kiểm tra bounds thật, pivot, hướng mesh, relative scale/location và độ khớp collider. Không giữ công thức scale cũ nếu asset cơ sở đổi kích thước.

### Bài tập 4

1. Sweep Actor không tự sweep collider ở mọi component con; root chỉ là SceneComponent không có hình học kiểm tra mong muốn. Cũng chưa biết tường có query block đúng hay không.
2. UBoxComponent làm root Movable, query collision; UStaticMeshComponent con NoCollision. Chỉnh box bao đúng vỏ bệ.
3. Kiểm tra root có đúng component/hình học không; collision enabled/object response của root; query collision và response của tường. Đồng thời xác nhận visual không bị nhầm thành collider đang sweep.
4. Ghi hierarchy, extent, cấu hình tường, state, hit actor và actual location. Một video “nhìn xuyên” không thay cho các dữ kiện đó. Chưa chạy thì ghi NOT RUN.
5. Moving base của Character còn yêu cầu behavior đứng/nhảy, tick order và có thể mạng. Root sweep chỉ giải một phần của chuyển động bệ.

### Bài tập 5

1. Phân loại các ca độc lập:
   - V1 Invalid: duration 0 ngoài miền và không được dùng làm mẫu số.
   - V2 Invalid: độ dài offset 0 nhỏ hơn 1 cm.
   - V3 hợp lệ theo miền số học của mẫu: độ dài đúng 2.000 cm và duration đúng 120 giây nằm trên biên được chấp nhận. Điều này chưa chứng minh level có hành lang trống.
   - V4 Invalid: Actor scale không bằng một trong dung sai.
2. V5: `eNext=min(1,97+0,08;2)=2` giây, alpha=1. Nếu không hit và actual đạt target trong dung sai, bệ Arrived ở B, không overshoot.
3. UI metadata chỉ hỗ trợ editor. Dữ liệu từ mã, thay đổi quy trình hoặc asset khác vẫn phải đi qua validation thật.
4. Sau hit, đồng hồ accepted còn ở bước hoàn tất trước đó, trong khi Actor có thể đã dịch một phần. Không dùng tỷ lệ đó để biểu thị vị trí thực. Mẫu dừng terminal và báo actual location.
5. Observed phải là `NOT RUN` cho mọi ca chưa thực hiện; không thay bằng expected.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Constructor thiết lập cấu trúc/defaults, có thể chạy cho CDO; vị trí instance dùng cho chuyến được lấy khi BeginPlay.
2. Không mâu thuẫn: một cái cho phép chỉnh trong editor, một cái giới hạn việc graph ghi property.
3. Để collider root là hình học va chạm duy nhất được thiết kế cho chuyển động, tránh nhầm collision nhìn thấy với collider được sweep.
4. bCanEverTick cho khả năng được cập nhật; bật/tắt Tick runtime quyết định lúc nào vòng cập nhật của Actor đang hoạt động.
5. Không. Khi sweep, bool có thể chỉ nói đã có chuyển động, không có nghĩa đã đến target. Cần xét hit và kết quả thực.
6. Không. ActiveDurationSeconds và EndWorld đã được chốt cho chuyến. Thay tham số để áp dụng cho phiên mới.
7. Vì mẫu chưa có chính sách phục hồi sau partial movement, kiểm tra vật cản lại hay xác định quỹ đạo tiếp tục. Dừng terminal là hành vi rõ và kiểm chứng được.
8. Không. Property reflection không tự truyền mạng; mẫu tắt replication và chưa có hợp đồng server/client.
9. Thời gian chủ động dùng tính alpha; world time còn gồm pause. Dùng nhầm sẽ làm bệ nhảy cóc khi resume.
10. Chứng minh attachment không mô phỏng đã đi theo cây transform. Chưa chứng minh rider rời, rigid body, CharacterMovement hay mạng.

</details>

## 15. Checklist nghiệm thu trước khi bàn giao

- [ ] Đang dùng đúng UE 5.6 và ghi rõ patch/build của môi trường thực.
- [ ] Lớp C++ có tên, export macro, generated include và dependency đúng module.
- [ ] Root là UBoxComponent Movable; visual là con và NoCollision.
- [ ] Không component liên quan nào bật physics simulation.
- [ ] Actor scale bằng một, không có parent đang điều khiển root.
- [ ] Người thiết kế hiểu box extent là nửa kích thước.
- [ ] Offset ghi rõ world-space cm; duration ghi rõ giây.
- [ ] A/B được lấy theo đúng instance khi BeginPlay.
- [ ] Blueprint con không chứa Timeline/Tick/Sequencer cùng ghi transform.
- [ ] Native validation được giữ lại, không chỉ dựa vào metadata clamp.
- [ ] Mỗi ca kiểm thử có expected riêng, observed chỉ điền bằng kết quả thực.
- [ ] Đã phân biệt ca không chặn, pause, invalid và blocked.
- [ ] Không gán nhầm thời gian accepted thành tiến độ thực sau partial hit.
- [ ] Không tự ghi PASS cho build, PIE hoặc package chưa thực hiện.
- [ ] Bàn giao ghi rõ chưa hỗ trợ rider, rigid-body transport và replication.
- [ ] Có thể giải thích một lựa chọn khác sẽ cần thay đổi hợp đồng nào, thay vì chỉ thêm checkbox.

## 16. Tài liệu tham khảo

Các nguồn Epic dưới đây được đối chiếu theo phiên bản hiển thị trên trang. Chúng giải thích hợp đồng API/editor, không chứng minh bộ mã của bài đã build hoặc chạy thành công.

1. [Properties — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): Tra `EditAnywhere`, `VisibleAnywhere`, `BlueprintReadOnly` và `Transient`; phân biệt quyền chỉnh trong editor với quyền graph ghi property.
2. [Metadata Specifiers — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/metadata-specifiers-in-unreal-engine?application_version=5.6): Tra metadata cho giao diện editor; không dùng metadata như validation runtime.
3. [Collision Response Reference — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/collision-response-reference-in-unreal-engine?application_version=5.6): Đối chiếu Query Only/Physics Only, object type và response của cả bệ lẫn vật chặn.
4. [Actor Ticking — Unreal Engine 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/actor-ticking-in-unreal-engine?application_version=5.6): Tra khả năng/bật tắt Tick, tick group và dependency; không suy ra hỗ trợ moving base chỉ từ `TG_PrePhysics`.
5. [AActor::SetActorLocation — Unreal Engine 5.5 API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor/SetActorLocation?application_version=5.5): Tra root-only sweep, partial movement và ý nghĩa bool trả về. Trang này chọn 5.5; khi dùng 5.6 cần đối chiếu chữ ký trong header engine như mục 6.3, không ghi là đã build 5.6.

Các nguồn bổ trợ đã dẫn ở mục tương ứng gồm Programming Quick Start, Components, Units of Measurement và Networking Overview UE 5.6. Dùng chúng để xem quy trình tạo lớp, cây component, đơn vị và giới hạn mạng; không mở rộng phạm vi kiểm chứng của ca mẫu.

Điểm cốt lõi của bài không phải làm một mesh di chuyển bằng mọi cách. Đó là tạo một lớp nền có ranh giới rõ: dữ liệu cấu hình dễ dùng cho Blueprint con, một chủ sở hữu chuyển động, lỗi có trạng thái quan sát được và kết quả chỉ được xác nhận khi có bằng chứng thực.
