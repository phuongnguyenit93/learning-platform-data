# Tạo module, lớp gameplay và đọc cấu trúc tệp header, source

> **Trọng tâm bài học:** Tổ chức module runtime và lớp gameplay thành một hợp đồng C++ xuyên module có thể kiểm chứng từ rule, header tới implementation; không lấy việc IDE nhìn thấy tệp làm bằng chứng build.
>
> **Nguyên tắc cốt lõi:** Dependency, include và API export là ba nghĩa vụ khác nhau, còn build thành công và hành vi đúng là hai lớp bằng chứng riêng. Mỗi kết luận phải gắn với đúng target, bản mã, instance và lượt thử, không suy ra từ log cũ hay bảng kỳ vọng.

## Mục tiêu học tập

Sau bài này, bạn cần tự làm được các việc sau:

1. Chỉ ra vai trò riêng của `.Build.cs`, `.Target.cs`, descriptor `.uproject`, header `.h` và implementation `.cpp`.
2. Thêm một runtime module có tên nhất quán, entry point hợp lệ và dependency một chiều.
3. Viết một `AActor` có reflection, root component và trạng thái độc lập theo từng instance.
4. Giải thích vì sao một public header cần dependency công khai và vì sao API macro không thay thế dependency.
5. Tạo lớp kế thừa ở module tiêu thụ để kiểm tra cả include, UHT, C++ và liên kết symbol.
6. Ghi nhận riêng kết quả build, nạp lớp và hành vi gameplay thay vì gộp tất cả thành “đã chạy được”.

Một lớp Actor có thể biên dịch trong module hiện tại nhưng thất bại ngay khi module khác kế thừa nó. Nguyên nhân không nhất thiết nằm trong thuật toán: header chưa thuộc giao diện công khai, dependency khai báo sai phía, hoặc symbol chưa được export. Bài này đi từ cấu trúc tệp tới một phép thử gọi C++ xuyên module để phân biệt các lớp vấn đề đó.

> Phạm vi thực hành: một dự án C++ đồ chơi tên **ModuleGallery**, một module runtime mới **ExhibitRuntime**, và hai lớp Actor. Các đoạn mã dưới đây là bộ fixture học tập được thiết kế cho UE 5.6. Chưa có lượt build, mở Editor hay chạy PIE nào được thực hiện để xác nhận chúng trong môi trường của bạn. Log và kết quả trong bài là **kỳ vọng cần kiểm chứng**, không phải bằng chứng đã chạy.

## 1. Bối cảnh và điều kiện bắt đầu

**Đầu vào của ca thực hành**

- Dự án **Blank, C++** mới tên `ModuleGallery`, dùng UE **5.6**, không lấy dự án sản phẩm thật làm nơi thử.
- Primary game module do template tạo có tên `ModuleGallery`; dự án có Game target và Editor target tương ứng.
- Bộ công cụ C++ phù hợp đã được kiểm tra trước. Bài này không hướng dẫn cài compiler, SDK hay sửa máy.
- Có thể đóng Editor, build target của chính dự án thử nghiệm và mở lại.
- Chưa cần mesh, tài sản tải ngoài, plugin, mạng hay cơ sở dữ liệu.

Nếu dự án đang có tên khác, hãy tạo bản thử đúng tên để theo bài hoặc lập bảng đổi tên nhất quán trước. Không đổi ngẫu nhiên một API macro rồi giữ nguyên các tên còn lại. Mọi thao tác tạo tệp, sửa cấu hình và lệnh build ở dưới đều là hướng dẫn cho người học trên bản thử của mình, không phải thao tác đã được thực hiện trên máy của bạn.

## 2. Bản đồ: project, target, module và lớp gameplay

Bốn khái niệm này trả lời bốn câu hỏi khác nhau:

| Khái niệm | Câu hỏi chính | Ví dụ trong bài |
|---|---|---|
| Project | Trò chơi và cấu hình tổng thể nằm ở đâu? | `ModuleGallery.uproject`, Content, Source |
| Target | Đang tạo loại chương trình nào, cho cấu hình/nền tảng nào? | `ModuleGalleryEditor` và `ModuleGallery` |
| Module | Nhóm mã nào có rule và ranh giới dependency riêng? | `ModuleGallery`, `ExhibitRuntime` |
| Gameplay class | Kiểu đối tượng nào tham gia thế giới trò chơi? | `AExhibitCounter`, `AGalleryCounterProbe` |

Một module có thể chứa nhiều lớp. Một plugin có thể chứa nhiều module. Thêm Actor không đồng nghĩa phải thêm module; thêm module cũng không đồng nghĩa phải tạo plugin. “Module” ở đây là đơn vị tổ chức/build của Unreal, **không phải C++20 module**. [Epic: Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6)

Trong bài, mô hình phụ thuộc là:

```mermaid
flowchart TD
    Target["Game hoặc Editor target"] -->|module gốc| Primary["ModuleGallery"]
    Primary -->|chứa| Probe["AGalleryCounterProbe"]
    Primary -->|public dependency| Runtime["ExhibitRuntime"]
    Runtime -->|công bố lớp| Counter["AExhibitCounter"]
    Probe -->|kế thừa và gọi C++| Counter
    Runtime -->|public dependency| Core["Core"]
    Runtime -->|public dependency| Object["CoreUObject"]
    Runtime -->|public dependency| Engine["Engine"]
```

Mỗi mũi tên có nhãn để phân biệt quan hệ chứa, module gốc và dependency; đây **không phải** thứ tự Actor bắt đầu chơi. Riêng cạnh `ModuleGallery → ExhibitRuntime` là chiều phụ thuộc C++ cần khai báo trong Build.cs, còn `AGalleryCounterProbe → AExhibitCounter` là quan hệ lớp sẽ thử qua biên đó. `ExhibitRuntime` không biết `AGalleryCounterProbe` tồn tại, nhờ vậy không có chiều ngược từ logic đếm về consumer.

Tách module ở đây nhằm làm rõ hợp đồng C++ và phép thử ranh giới. Với một trò chơi rất nhỏ, giữ cả hai lớp trong một module có thể đơn giản hơn. Không chia module theo số lượng tệp hoặc vì muốn mọi thư mục đều có một DLL.

## 3. Kế hoạch tệp và hợp đồng đặt tên

Cấu trúc đích, lược bỏ các tệp template không liên quan:

```text
ModuleGallery/
├── ModuleGallery.uproject
└── Source/
    ├── ModuleGallery.Target.cs
    ├── ModuleGalleryEditor.Target.cs
    ├── ModuleGallery/
    │   ├── ModuleGallery.Build.cs
    │   ├── Public/
    │   │   └── GalleryCounterProbe.h
    │   ├── Private/
    │   │   └── GalleryCounterProbe.cpp
    │   └── ... tệp primary module đã có, giữ nguyên
    └── ExhibitRuntime/
        ├── ExhibitRuntime.Build.cs
        ├── Public/
        │   └── ExhibitCounter.h
        └── Private/
            ├── ExhibitRuntimeModule.cpp
            └── ExhibitCounter.cpp
```

Tệp primary entry của template có thể nằm ngay trong thư mục `ModuleGallery`. Bài này **không yêu cầu di chuyển** tệp đó vào `Private`. Chỉ bổ sung hai thư mục cho lớp consumer nếu chưa có.

Kiểm tra các tên sau trước khi viết nội dung:

| Vị trí | Tên phải dùng |
|---|---|
| Thư mục module mới | `Source/ExhibitRuntime` |
| Tệp rule | `ExhibitRuntime.Build.cs` |
| Lớp C# trong rule | `ExhibitRuntime : ModuleRules` |
| Constructor của rule | `ExhibitRuntime(ReadOnlyTargetRules Target)` |
| Tên module trong macro entry | `ExhibitRuntime` |
| Trường Name trong descriptor | `ExhibitRuntime` |
| API macro của lớp thuộc module mới | `EXHIBITRUNTIME_API` |
| Tên lớp Actor, có tiền tố Unreal | `AExhibitCounter` |
| Header do UHT sinh, theo tên tệp header | `ExhibitCounter.generated.h` |

Tên module, tên lớp và tên tệp có liên quan nhưng **không phải một giá trị duy nhất**. Không viết `AExhibitCounter.generated.h` vì lớp có tiền tố `A`; header gốc của nó vẫn là `ExhibitCounter.h`.

### Public và Private có ba nghĩa dễ lẫn

- Thư mục `Public` định vị header được thiết kế làm giao diện cho module khác.
- `public:` hoặc `private:` trong C++ điều khiển truy cập thành viên lớp.
- `BlueprintCallable`, `BlueprintPure` và các specifier reflection điều khiển khả năng sử dụng qua hệ thống Unreal/Blueprint.

Đưa header vào `Public` không biến mọi thành viên private thành public. Đánh dấu hàm `BlueprintCallable` cũng không tự thêm module vào `Build.cs` của bên tiêu thụ.

## 4. Tạo rule và entry point cho ExhibitRuntime

### 4.1. Tệp ExhibitRuntime.Build.cs

Tạo tệp này trong đúng thư mục gốc của module mới:

```csharp
using UnrealBuildTool;

public class ExhibitRuntime : ModuleRules
{
    public ExhibitRuntime(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine"
            }
        );
    }
}
```

Đây là mã C# cấu hình build, không phải mã C++ chạy trong level. Trong fixture này, giao diện public kế thừa `AActor` và sử dụng các kiểu của Unreal nên các module nền được khai báo công khai. Một module chỉ dùng Engine trong implementation có thể có cấu trúc dependency khác; không sao chép máy móc mọi dependency vào `PublicDependencyModuleNames`.

Không cần thêm `PublicIncludePaths` trỏ tới chính thư mục `Public` chỉ để include `ExhibitCounter.h` theo cấu trúc chuẩn này. Cũng không thêm đường dẫn `../ExhibitRuntime/Private` để truy cập “cho tiện”. Nếu cần header Private từ module khác, hãy xem lại ranh giới trước.

### 4.2. Tệp Private/ExhibitRuntimeModule.cpp

```cpp
#include "Modules/ModuleManager.h"

IMPLEMENT_MODULE(FDefaultModuleImpl, ExhibitRuntime);
```

Module không có tài nguyên dùng chung cần khởi tạo/giải phóng nên dùng implementation mặc định. Không cần tạo một header riêng chỉ để chứa entry này. Cách thêm module runtime tối giản được mô tả trong [Epic: Creating a Gameplay Module](https://dev.epicgames.com/documentation/unreal-engine/how-to-make-a-gameplay-module-in-unreal-engine?application_version=5.6).

**Không** chép `IMPLEMENT_PRIMARY_GAME_MODULE` từ primary module sang đây. Trong phạm vi project thử nghiệm, giữ đúng primary entry đã được template tạo cho `ModuleGallery`; module bổ sung dùng `IMPLEMENT_MODULE`.

`IMPLEMENT_MODULE` đăng ký implementation của module với cơ chế module của Unreal. Nó không đặt Actor vào map, không gọi `BeginPlay` thay cho Actor và không tự chạy thuật toán đếm.

### 4.3. Bổ sung descriptor mà không phá project

Trong `ModuleGallery.uproject`, tìm trường `Modules`. Giữ entry primary và thêm entry mới. Khối JSON dưới đây **chỉ minh họa trường cần hợp nhất**, không phải toàn bộ nội dung thay thế của `.uproject`:

```json
{
  "Modules": [
    {
      "Name": "ModuleGallery",
      "Type": "Runtime",
      "LoadingPhase": "Default"
    },
    {
      "Name": "ExhibitRuntime",
      "Type": "Runtime",
      "LoadingPhase": "Default"
    }
  ]
}
```

Giữ nguyên `FileVersion`, `EngineAssociation`, plugin, platform và mọi cấu hình khác đã có. Nếu entry primary có các trường bổ sung, giữ chúng. JSON không chứa comment hoặc dấu phẩy cuối danh sách.

`Runtime` phù hợp vì lớp đếm phải dùng được trong game, không chỉ trong Editor. `Default` đủ cho fixture, không yêu cầu khởi tạo sớm. Không thêm dependency giữa Actor bằng cách đoán một `LoadingPhase` sớm hơn.

Một entry trong descriptor không thay thế khai báo dependency C++ trong `Build.cs`. Ngược lại, có dependency cũng không phải lý do bỏ qua cấu hình module trong descriptor của ca này.

## 5. Lớp AExhibitCounter: đọc header như một hợp đồng

Yêu cầu gameplay là một quầy đếm khách tham quan:

- Mỗi Actor có giới hạn riêng, hợp lệ từ **1 đến 8**.
- Đầu lượt chơi, số lượt đã chấp nhận là **0**.
- Mỗi yêu cầu chỉ tăng **1** khi đã sẵn sàng và chưa đầy.
- Từ chối yêu cầu không làm đổi số đếm.
- Cấu hình ngoài khoảng không tự được sửa im lặng; Actor báo chưa sẵn sàng.
- Không Tick, không timer, không trạng thái static dùng chung giữa các quầy.

### 5.1. Public/ExhibitCounter.h đầy đủ

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ExhibitCounter.generated.h"

class USceneComponent;

UCLASS(Blueprintable)
class EXHIBITRUNTIME_API AExhibitCounter : public AActor
{
    GENERATED_BODY()

public:
    AExhibitCounter();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|Counter")
    bool TryAddOne();

    UFUNCTION(BlueprintPure, Category = "Exhibit|Counter")
    bool IsCounterReady() const;

    UFUNCTION(BlueprintPure, Category = "Exhibit|Counter")
    int32 GetAcceptedCount() const;

    UFUNCTION(BlueprintPure, Category = "Exhibit|Counter")
    int32 GetEffectiveCapacity() const;

protected:
    virtual void BeginPlay() override;

private:
    UPROPERTY(VisibleAnywhere, Category = "Exhibit|Components")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(EditAnywhere, Category = "Exhibit|Config")
    int32 Capacity = 3;

    UPROPERTY(VisibleInstanceOnly, Transient, Category = "Exhibit|State")
    int32 AcceptedCount = 0;

    UPROPERTY(VisibleInstanceOnly, Transient, Category = "Exhibit|State")
    int32 EffectiveCapacity = 0;

    UPROPERTY(VisibleInstanceOnly, Transient, Category = "Exhibit|State")
    bool bCounterReady = false;
};
```

### 5.2. Những phần phải hiểu, không chỉ chép

**Include trực tiếp.** Lớp kế thừa `AActor` nên cần định nghĩa từ `GameFramework/Actor.h`. Header tự đáp ứng nhu cầu của nó, không trông chờ một `.cpp` tình cờ include trước.

**Generated header.** `ExhibitCounter.generated.h` là include cuối cùng trong header này. UHT sinh tệp đó khi xử lý reflection; người học không tự tạo hay sửa nó. Forward declaration `class USceneComponent;` đặt sau các include không vi phạm quy tắc “include cuối”.

**Reflection.** `UCLASS` và `GENERATED_BODY` đưa lớp vào cơ chế đối tượng của Unreal. Đây không phải thay thế cho cú pháp, constructor hoặc quy tắc kiểu của C++. [Epic: Gameplay Classes](https://dev.epicgames.com/documentation/en-us/unreal-engine/gameplay-classes-in-unreal-engine?application_version=5.6)

**API export.** `EXHIBITRUNTIME_API` đặt trên lớp để module khác có thể sử dụng các symbol của nó trong kiểu build modular phù hợp. API macro thay đổi ý nghĩa theo kiểu build; không phải mọi target/nền tảng đều tạo DLL riêng. Không dùng `MODULEGALLERY_API` cho lớp thuộc `ExhibitRuntime` và không tự `#define` macro này để che lỗi. [Epic: Module API Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-api-specifiers-in-unreal-engine?application_version=5.6)

**Command và query.** `TryAddOne` có thể đổi trạng thái, trả `bool` để người gọi xử lý cả thành công lẫn từ chối. Ba hàm `BlueprintPure` chỉ trả dữ liệu. Không đặt thao tác tăng đếm trong pure getter; Blueprint có thể đánh giá pure node theo nhu cầu chứ không theo ý định “một lần bấm là một lần chạy”. [Epic: UFunctions](https://dev.epicgames.com/documentation/en-us/unreal-engine/ufunctions-in-unreal-engine?application_version=5.6)

**Cấu hình và trạng thái.** `Capacity` là giá trị nhập; `EffectiveCapacity` là giá trị đã được chấp nhận cho lượt chơi. Việc tách hai biến giúp biểu diễn cấu hình không hợp lệ mà không phải giả vờ “0 là sức chứa hợp lệ”.

**Property.** `EditAnywhere` cho phép chỉnh cấu hình trong các ngữ cảnh Editor phù hợp; nó không có nghĩa “tự replicate” hoặc “tự lưu tiến trình”. Các giá trị state có `Transient` và được reset trong `BeginPlay`. Con trỏ component được phản chiếu bằng `UPROPERTY` để Unreal theo dõi tham chiếu. [Epic: Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6)

Bài cố ý **không** đặt metadata clamp trên `Capacity`: cần nhập được giá trị 0 để thử nhánh từ chối. Với công cụ sản phẩm, gợi ý miền nhập trong Editor có thể hữu ích, nhưng không thay thế kiểm tra logic tại nơi tiêu thụ cấu hình.

## 6. Lớp AExhibitCounter: implementation và bất biến trạng thái

### 6.1. Private/ExhibitCounter.cpp đầy đủ

```cpp
#include "ExhibitCounter.h"

#include "Components/SceneComponent.h"
#include "Logging/LogMacros.h"

DEFINE_LOG_CATEGORY_STATIC(LogExhibitCounter, Log, All);

AExhibitCounter::AExhibitCounter()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void AExhibitCounter::BeginPlay()
{
    Super::BeginPlay();

    AcceptedCount = 0;
    EffectiveCapacity = 0;
    bCounterReady = false;

    if (Capacity < 1 || Capacity > 8)
    {
        UE_LOG(
            LogExhibitCounter,
            Warning,
            TEXT("MC_CONFIG actor=%s ready=false requested=%d"),
            *GetPathName(),
            Capacity
        );
        return;
    }

    EffectiveCapacity = Capacity;
    bCounterReady = true;

    UE_LOG(
        LogExhibitCounter,
        Display,
        TEXT("MC_READY actor=%s count=%d cap=%d"),
        *GetPathName(),
        AcceptedCount,
        EffectiveCapacity
    );
}

bool AExhibitCounter::TryAddOne()
{
    if (!bCounterReady || AcceptedCount >= EffectiveCapacity)
    {
        return false;
    }

    ++AcceptedCount;
    return true;
}

bool AExhibitCounter::IsCounterReady() const
{
    return bCounterReady;
}

int32 AExhibitCounter::GetAcceptedCount() const
{
    return AcceptedCount;
}

int32 AExhibitCounter::GetEffectiveCapacity() const
{
    return EffectiveCapacity;
}
```

### 6.2. Đọc quan hệ khai báo và định nghĩa

Lấy một cặp làm mẫu:

```cpp
// Trong header:
int32 GetAcceptedCount() const;

// Trong source:
int32 AExhibitCounter::GetAcceptedCount() const
{
    return AcceptedCount;
}
```

Ở source, `AExhibitCounter::` xác định lớp sở hữu hàm. `const` phải khớp với khai báo; thêm hoặc bỏ nó tạo ra chữ ký khác. Kiểu trả về và danh sách tham số cũng phải khớp. Một prototype đúng cú pháp nhưng thiếu định nghĩa có thể chỉ lộ lỗi khi có nơi thực sự gọi tới.

Thành viên dữ liệu instance được khai báo một lần trong lớp. Không tạo thêm `static int32 AcceptedCount` ở `.cpp`: điều đó thay đổi mô hình thành trạng thái dùng chung hoặc biến khác, không phải cách “hoàn thiện phần source”.

Quy tắc include của fixture là include header tương ứng trước, rồi include những kiểu implementation thực sự sử dụng. `USceneComponent` được forward declare trong header nhưng cần định nghĩa đầy đủ trong source khi tạo subobject. Không chữa thiếu include bằng `Engine.h` hoặc nhờ PCH tình cờ chứa sẵn mọi thứ. [Epic: Include What You Use](https://dev.epicgames.com/documentation/en-us/unreal-engine/include-what-you-use-iwyu-for-unreal-engine-programming?application_version=5.6)

### 6.3. Constructor làm cấu trúc; BeginPlay mở một lượt chơi

Constructor tạo root component với tên ổn định. Root không có mesh nên Actor không tự có hình khối nhìn thấy trong màn chơi. Tên `SceneRoot` không phải đường dẫn tài sản.

Constructor có thể tham gia quá trình dựng mặc định của lớp; không dùng nó làm bằng chứng “người chơi đã vào map”. `BeginPlay` phù hợp hơn để reset trạng thái lượt chơi của Actor trong ca này. Giữ lời gọi `Super::BeginPlay()` trước phần khởi tạo tiếp theo của lớp.

Actor được đặt sẵn và Actor spawn trong runtime không đi qua mọi bước khởi tạo giống hệt nhau. Bài chỉ dùng Actor đặt sẵn và không dựa vào thứ tự `BeginPlay` giữa hai Actor khác nhau. [Epic: Actor Lifecycle](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6)

Dùng root component tường minh giúp Actor có cấu trúc transform rõ ràng để đặt trong level; đây không phải component va chạm hoặc hình ảnh. [Epic: Components](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6)

### 6.4. Chứng minh điều kiện biên trước khi chạy

Sau `BeginPlay` có hai trạng thái:

| Điều kiện cấu hình | Ready | EffectiveCapacity | AcceptedCount |
|---|---:|---:|---:|
| `1 <= Capacity <= 8` | true | Capacity | 0 |
| Ngoài khoảng | false | 0 | 0 |

Khi sẵn sàng, giữ bất biến:

```text
0 <= AcceptedCount <= EffectiveCapacity <= 8
```

- Nếu đã đầy, hàm trả false trước phép cộng, nên không vượt giới hạn.
- Nếu chưa đầy, số đếm cũ tối đa là `EffectiveCapacity - 1`; cộng 1 vẫn trong miền.
- Nếu chưa sẵn sàng, hàm không đổi dữ liệu.
- Không có đường tăng khác trong fixture; các state là private.
- Miền tối đa 8 làm rõ rằng phép cộng của ca này không có rủi ro tràn `int32`.

Đây là suy luận từ mã, không thay cho kết quả build/runtime. Nó giúp biết phải tìm bằng chứng gì ở phép thử sau.

## 7. Dùng lớp từ primary module để kiểm tra ranh giới thật

Nếu chỉ tạo `AExhibitCounter` rồi nhìn thấy tên trong Editor, bạn chưa trực tiếp thử một module C++ khác gọi các định nghĩa của nó. Ta thêm subclass vào primary module.

### 7.1. Thêm dependency đúng phía

Vì `Public/GalleryCounterProbe.h` sẽ include `ExhibitCounter.h` và kế thừa `AExhibitCounter`, `ModuleGallery` công khai phụ thuộc vào `ExhibitRuntime`.

Với đúng dự án Blank tối giản của bài, `Source/ModuleGallery/ModuleGallery.Build.cs` có thể có nội dung sau:

```csharp
using UnrealBuildTool;

public class ModuleGallery : ModuleRules
{
    public ModuleGallery(ReadOnlyTargetRules Target) : base(Target)
    {
        PCHUsage = PCHUsageMode.UseExplicitOrSharedPCHs;

        PublicDependencyModuleNames.AddRange(
            new string[]
            {
                "Core",
                "CoreUObject",
                "Engine",
                "ExhibitRuntime"
            }
        );
    }
}
```

**Nếu template của bạn đã có dependency khác**, không thay toàn bộ tệp bằng ví dụ rồi xóa chúng. Giữ constructor/rule hiện có và thêm duy nhất `"ExhibitRuntime"` vào danh sách public thích hợp. Chẳng hạn, một template có mã nhập liệu vẫn cần các module input của nó.

Quyết định public/private dựa vào **giao diện module có lộ kiểu của dependency không**, không dựa vào việc tên biến có nằm dưới `private:` trong một lớp.

Hai tình huống đối chiếu:

| Cách dùng ở module tiêu thụ | Dependency phù hợp |
|---|---|
| Public header kế thừa hoặc include kiểu của module khác | Public |
| Chỉ implementation `.cpp` dùng kiểu của module khác, public header không cần nó | Private thường phù hợp |

Không thêm `ModuleGallery` vào Build.cs của `ExhibitRuntime` để làm “hai bên nhận ra nhau”. Đồ thị cần giữ một chiều. Ý nghĩa chính thức của hai danh sách dependency có thể tra ở [Epic: Module Properties](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-properties-in-unreal-engine?application_version=5.6).

### 7.2. Public/GalleryCounterProbe.h đầy đủ

```cpp
#pragma once

#include "CoreMinimal.h"
#include "ExhibitCounter.h"
#include "GalleryCounterProbe.generated.h"

UCLASS(Blueprintable)
class MODULEGALLERY_API AGalleryCounterProbe : public AExhibitCounter
{
    GENERATED_BODY()

protected:
    virtual void BeginPlay() override;
};
```

Lớp probe thuộc `ModuleGallery` nên dùng `MODULEGALLERY_API`. Lớp gốc thuộc `ExhibitRuntime` nên dùng `EXHIBITRUNTIME_API`. Chúng không dùng chung macro chỉ vì cùng một project.

### 7.3. Private/GalleryCounterProbe.cpp đầy đủ

```cpp
#include "GalleryCounterProbe.h"

#include "Logging/LogMacros.h"

DEFINE_LOG_CATEGORY_STATIC(LogGalleryProbe, Log, All);

void AGalleryCounterProbe::BeginPlay()
{
    Super::BeginPlay();

    if (!IsCounterReady())
    {
        UE_LOG(
            LogGalleryProbe,
            Warning,
            TEXT("MC_PROBE_BLOCKED actor=%s reason=not_ready"),
            *GetPathName()
        );
        return;
    }

    UE_LOG(
        LogGalleryProbe,
        Display,
        TEXT("MC_PROBE_START actor=%s count=%d cap=%d"),
        *GetPathName(),
        GetAcceptedCount(),
        GetEffectiveCapacity()
    );

    for (int32 Step = 1; Step <= 4; ++Step)
    {
        const int32 Before = GetAcceptedCount();
        const bool bApplied = TryAddOne();

        UE_LOG(
            LogGalleryProbe,
            Display,
            TEXT("MC_STEP actor=%s step=%d before=%d applied=%s after=%d cap=%d"),
            *GetPathName(),
            Step,
            Before,
            bApplied ? TEXT("true") : TEXT("false"),
            GetAcceptedCount(),
            GetEffectiveCapacity()
        );
    }
}
```

`Super::BeginPlay()` ở đây gọi implementation của `AExhibitCounter` trước khi query state trên **chính instance đó**. Vì vậy probe không phải đoán một Actor quản lý khác đã chạy trước hay chưa.

Vòng lặp có đúng bốn yêu cầu trên mỗi probe hợp lệ. Đây là **bộ phát thao tác thử nghiệm**, không phải mô hình điều khiển người chơi. Khi làm gameplay thật, có thể gọi `TryAddOne` từ sự kiện tương tác phù hợp thay vì tự chạy bốn lần.

Category log là static theo tệp implementation, không đòi export thêm một biến log cho module khác. Các nhãn `MC_` do fixture quy ước để lọc dấu vết; chúng không phải mã lỗi Unreal có sẵn. [Epic: Logging](https://dev.epicgames.com/documentation/en-us/unreal-engine/logging-in-unreal-engine?application_version=5.6)

## 8. Target và đường đi từ mã nguồn đến Editor

### 8.1. Giữ Target theo template, không biến nó thành Build.cs

Hai tệp target sẵn có cần giữ primary module làm điểm gốc. Ví dụ phần liên quan trong mỗi constructor là:

```csharp
ExtraModuleNames.AddRange(new string[] { "ModuleGallery" });
```

Đây **chỉ là một đoạn bên trong constructor target đã có**, không phải tệp target đầy đủ. Giữ nguyên các thiết lập phiên bản và các rule template sinh ra.

- `ModuleGallery.Target.cs` có lớp target của game với `TargetType.Game`.
- `ModuleGalleryEditor.Target.cs` có lớp target Editor với `TargetType.Editor`.
- `ExhibitRuntime` đã nằm trong chuỗi dependency đi từ primary module nên không cần thêm nó thành một root riêng chỉ để chữa lỗi include.

Target mô tả sản phẩm cần build; Build.cs của module mô tả quan hệ mã. Không thêm `ExhibitRuntime` vào ExtraModuleNames rồi bỏ dependency của module tiêu thụ. [Epic: Target Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-build-tool-target-reference?application_version=5.6)

### 8.2. Các bước xử lý không phải cùng một phép kiểm tra

```text
Descriptor + Target + Build.cs
              |
              v
UBT chọn module, cấu hình build và gọi các công đoạn cần thiết
              |
              v
UHT xử lý các khai báo reflection có liên quan
              |
              v
C++ compile -> link -> binary có thể nạp
              |
              v
Editor nạp lớp -> đặt Actor -> PIE -> kiểm tra hành vi
```

Đây là sơ đồ khái niệm để đọc lỗi, không phải cam kết mọi dòng log build luôn xuất hiện đúng tuần tự như hình. UBT điều phối build; việc phân tích/sinh mã reflection của UHT diễn ra trước công đoạn C++ tương ứng. [Epic: Unreal Header Tool](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-header-tool-for-unreal-engine?application_version=5.6)

- IDE thấy tệp không chứng minh UBT nhận đúng module.
- UHT qua không chứng minh các hàm C++ đều có định nghĩa.
- Compile từng tệp qua không chứng minh link xuyên module qua.
- Build Editor qua không chứng minh level đã chứa đúng subclass.
- PIE chạy không lỗi không chứng minh đủ các nhánh từ chối và reset.

Bằng chứng cần gắn với từng bước. Dòng “build succeeded” cũ trước khi thêm module không được dùng để xác nhận thay đổi mới.

### 8.3. Quy trình build có chủ đích

1. Lưu và đóng Unreal Editor của project thử.
2. Kiểm tra các tệp mới đúng cây thư mục; không tự tạo `.generated.h`.
3. Kiểm tra JSON `.uproject` hợp lệ và dependency một chiều.
4. Generate/refresh project files từ `.uproject` đúng engine association; nhãn menu cụ thể có thể khác theo tích hợp IDE.
5. Build **ModuleGalleryEditor, Win64, Development** trên Windows của ca này.
6. Nếu thành công, mở lại đúng `ModuleGallery.uproject` rồi kiểm tra lớp mới.
7. Chỉ sau đó thực hiện các phép thử PIE ở mục 9.

Không dựa duy nhất vào Live Coding cho đợt thêm module và thay cấu trúc reflected class này. Một lượt đóng Editor, build và mở mới dễ phân biệt binary cũ với mã mới hơn. Nếu build lỗi, đọc lỗi nguyên nhân đầu tiên; không xóa hàng loạt `Saved`, asset hoặc toàn bộ thư mục dự án.

Ví dụ PowerShell dưới đây là **lệnh cho người học chủ động chạy**, không được thực thi trong quá trình soạn bài. Hai đường dẫn chỉ là ví dụ và phải thay bằng đường dẫn thực của bản lab:

```powershell
$EngineRoot = "D:\Epic\UE_5.6"
$ProjectFile = "D:\Lab\ModuleGallery\ModuleGallery.uproject"
$BuildBat = Join-Path $EngineRoot "Engine\Build\BatchFiles\Build.bat"

if (-not (Test-Path -LiteralPath $ProjectFile -PathType Leaf)) {
    throw "Khong tim thay project lab."
}
if (-not (Test-Path -LiteralPath $BuildBat -PathType Leaf)) {
    throw "Khong tim thay Build.bat cua engine da chon."
}

& $BuildBat "ModuleGalleryEditor" "Win64" "Development" "-Project=$ProjectFile" "-WaitMutex"
$BuildExit = $LASTEXITCODE
if ($BuildExit -ne 0) {
    throw "Editor target build that bai; exit code = $BuildExit. Doc log truoc khi mo Editor."
}
```

Chọn đường dẫn engine đúng phiên bản dự án; không dùng lệnh này để “nâng cấp” project. Nếu muốn kiểm tra thêm Game target, có thể build `ModuleGallery Win64 Development` trên cùng bản lab. **Build Game target không đồng nghĩa cook, package hoặc chạy bản phát hành**. Bài chưa xác nhận bất kỳ nền tảng nào ngoài phạm vi fixture.

## 9. Phép thử end-to-end: hai quầy độc lập và cấu hình bị chặn

### 9.1. Chuẩn bị level mà không cần tài sản ngoài

Sau khi Editor mở lại với build mới:

1. Tạo một level thử nghiệm và lưu với tên tùy chọn, chẳng hạn `L_ModuleGallery`.
2. Từ lớp native `AGalleryCounterProbe`, tạo Blueprint child `BP_CounterProbe`.
3. Trong Blueprint này, giữ Capacity mặc định là 3; compile/save Blueprint.
4. Đặt hai instance vào level, đặt Actor Label là `A_Three` và `B_Two`.
5. Chọn từng instance, chỉnh Capacity của A thành **3**, B thành **2**.
6. Nếu thêm vật thể minh họa, dùng component hình học đơn giản do bạn tạo trong Blueprint; không thêm logic đếm khác.
7. Có thể đặt một instance **AExhibitCounter gốc** làm đối chứng, Capacity 3, Actor Label `Control_Base`. Không gắn mã gọi `TryAddOne` cho nó.

Actor không có mesh là bình thường. Kết quả quan trọng là count, readiness và dấu vết, không phải có nhìn thấy một hình hộp hay không. Chọn đúng native subclass hoặc Blueprint con của nó; Actor gốc không tự chạy vòng lặp probe.

`GetPathName()` trong log là object path runtime, **không nhất thiết giống Actor Label**. Trước khi ghi nhận kết quả, ánh xạ instance/path từ thế giới PIE hoặc ghi lại dòng start của từng object với cap tương ứng. Không suy ra A hay B chỉ từ thứ tự log.

### 9.2. R1: bốn lệnh cho mỗi instance

Mở Output Log, lọc `MC_`, bắt đầu PIE. Với A cap 3 và B cap 2, kỳ vọng theo từng Actor là:

| Actor theo cấu hình | Step | Before | Applied | After | Cap |
|---|---:|---:|---|---:|---:|
| A, Capacity 3 | 1 | 0 | true | 1 | 3 |
| A, Capacity 3 | 2 | 1 | true | 2 | 3 |
| A, Capacity 3 | 3 | 2 | true | 3 | 3 |
| A, Capacity 3 | 4 | 3 | false | 3 | 3 |
| B, Capacity 2 | 1 | 0 | true | 1 | 2 |
| B, Capacity 2 | 2 | 1 | true | 2 | 2 |
| B, Capacity 2 | 3 | 2 | false | 2 | 2 |
| B, Capacity 2 | 4 | 2 | false | 2 | 2 |

Mỗi probe hợp lệ có một `MC_PROBE_START` với count 0 và bốn `MC_STEP`. Dòng `MC_READY` của lớp gốc xuất hiện trước start của **cùng instance**, vì lời gọi Super đã hoàn tất.

Không yêu cầu toàn bộ log A xuất hiện trước B hoặc ngược lại. Actor đối chứng có `MC_READY`, count 0, nhưng **không có MC_STEP** vì không chứa probe. Nếu đối chứng cũng tăng, có một nguồn lệnh ngoài fixture hoặc bạn đã chọn nhầm lớp.

Một dòng minh họa định dạng, **không phải log đã thu được**:

```text
MC_STEP actor=<object-path-cua-A-trong-PIE> step=4 before=3 applied=false after=3 cap=3
```

Không cần khớp timestamp, tiền tố category hoặc đường dẫn thế giới PIE giữa hai lần chạy. Cần khớp định danh instance và các trường dữ liệu.

### 9.3. R2: reset khi bắt đầu lượt chơi mới

Dừng PIE, bảo đảm cấu hình level đã lưu đúng, rồi mở lượt PIE mới:

- Start count lại là 0, không phải 3 hoặc 2 từ lượt trước.
- A kết thúc ở 3, B ở 2 sau bốn yêu cầu như R1.
- Không gộp log lượt cũ vào kết quả mới.
- Đây không phải phép thử save game. Fixture không lưu tiến trình qua phiên chạy.

Để kiểm tra thêm khả năng mở lại, dừng PIE, đóng Editor bình thường, mở lại project/level đã lưu rồi chạy lại. Ghi riêng phép thử này; thành công ở một lượt PIE chưa chứng minh đã mở lại đúng asset và binary.

### 9.4. R3: cấu hình không hợp lệ

Trên bản sao level hoặc một lượt thử độc lập:

1. Chỉ giữ một probe đang xét, đặt Capacity = **0** trong instance.
2. Bắt đầu lượt PIE mới.
3. Tìm cùng object path trong log.

Kỳ vọng: `MC_CONFIG` với requested 0, sau đó `MC_PROBE_BLOCKED`. Count bằng 0, effective capacity bằng 0 và ready false. Không có bốn `MC_STEP` cho probe này vì hàm override return sớm.

Đừng đổi Capacity trên một instance đã qua `BeginPlay` rồi chờ `EffectiveCapacity` tự cập nhật. Bài không triển khai cơ chế đổi cấu hình động. Muốn kiểm tra giá trị khác, dừng và tạo lượt thử mới với cấu hình đã chọn.

### 9.5. R4: đổi dữ kiện, không đổi thuật toán

Tạo lượt độc lập với một probe Capacity = **1**. Bốn lần gọi phải trả `true, false, false, false` và kết thúc count 1. R4 ngăn việc “chỉ đúng bộ số 3/2” bị nhầm với giải pháp đúng.

Nếu muốn kiểm tra biên trên, dùng Capacity = 8 nhưng lưu ý probe chỉ phát bốn lệnh: count cuối 4, **chưa phải phép thử đầy quầy**. Muốn chứng minh nhánh đầy ở 8 cần thiết kế thêm số lệnh đủ lớn trong bản thử riêng, không suy diễn từ bốn lần gọi.

## 10. Sản phẩm mẫu: ModuleGallery đầu-cuối và hồ sơ nghiệm thu

**Kịch bản:** người phụ trách một phòng trưng bày cần hai quầy đếm độc lập, chỉ nhận khách trong sức chứa được cấu hình. Bộ lab ModuleGallery dùng A cap 3, B cap 2, một Actor gốc làm đối chứng và các lượt riêng cap 0/cap 1 để chứng minh cả đường bình thường lẫn ngoại lệ. Đây là fixture học tập, không phải hệ thống bán vé, đa luồng, multiplayer hay lưu tiến trình.

**Sản phẩm đầu ra** là trọn bộ mã hoàn chỉnh ở mục 4–7, các cấu hình hợp nhất có phạm vi ở mục 4.3 và 8.1, level được người học tạo theo mục 9, cùng phiếu bằng chứng dưới đây. Không cần viết thêm một hàm bị lược bỏ để thuật toán đếm hoạt động; project Blank, entry primary và target chuẩn vẫn do template UE 5.6 cung cấp.

| Thành phần bàn giao | Vị trí cụ thể / nguồn nội dung | Điều kiện đối chiếu tĩnh |
|---|---|---|
| Rule module cung cấp | `Source/ExhibitRuntime/ExhibitRuntime.Build.cs`, mục 4.1 | Đúng lớp rule, constructor và ba public dependency nền |
| Entry module cung cấp | `Source/ExhibitRuntime/Private/ExhibitRuntimeModule.cpp`, mục 4.2 | `IMPLEMENT_MODULE`, không tạo primary entry thứ hai |
| Hợp đồng và hiện thực quầy | `Source/ExhibitRuntime/Public/ExhibitCounter.h` và `Private/ExhibitCounter.cpp`, mục 5–6 | API export đúng chủ sở hữu, generated include đúng chỗ, state instance có guard |
| Rule consumer | `Source/ModuleGallery/ModuleGallery.Build.cs`, mục 7.1 | Public dependency tới ExhibitRuntime vì header consumer lộ base class |
| Hợp đồng và hiện thực probe | `Source/ModuleGallery/Public/GalleryCounterProbe.h` và `Private/GalleryCounterProbe.cpp`, mục 7.2–7.3 | Gọi Super trước query, phát đúng bốn lệnh khi ready |
| Descriptor và target có sẵn | `ModuleGallery.uproject`, `Source/ModuleGallery.Target.cs`, `Source/ModuleGalleryEditor.Target.cs` | Hợp nhất module entry, giữ cấu hình/primary entry template, không thay cả project bằng snippet |
| Asset và bằng chứng thực hành | Level `L_ModuleGallery`, Blueprint child `BP_CounterProbe`, phiếu mục 10.2 | Xác nhận parent native, override cap theo instance, tách expected khỏi actual |

Chuỗi thực hiện của người học là **kiểm bộ tên → hợp nhất rule/descriptor → build Editor target mới → mở lại đúng project → dựng level → R1 → lượt mới R2 → lượt độc lập R3/R4 → ghi phiếu**. Nếu build/link không qua thì dừng tại cổng tương ứng, không điền runtime PASS. Nếu cap 0 bị chặn đúng thiết kế, đó là kết quả mong đợi của ca ngoại lệ, không phải lý do ép cap thành 1.

Một sản phẩm bài tập đầy đủ không chỉ là ảnh chụp lớp xuất hiện trong Content Browser. Nó gồm nguồn mã, mô tả cấu hình, kết quả build và ghi nhận hành vi theo từng ca.

### 10.1. Ma trận nghiệm thu

| Cổng | Điều kiện cần kiểm | Bằng chứng cần ghi | Chưa đủ nếu chỉ có |
|---|---|---|---|
| G1. Tên và vị trí | Bộ tên module/rule/entry/descriptor nhất quán | Danh sách đường dẫn và tên | Tên thư mục trong IDE |
| G2. Biên giao diện | Header gốc ở Public, không include Private xuyên module | Hai header và đồ thị dependency | Tắt cảnh báo IDE |
| G3. Rule | Primary public-depend ExhibitRuntime; không có chiều ngược | Đoạn Build.cs liên quan | Thêm module vào Target |
| G4. Reflection | UHT xử lý được hai lớp và generated include | Log của build mới | Tự tạo generated.h |
| G5. Native linkage | Consumer gọi được hàm định nghĩa ở module gốc | Editor target build có link thành công | Compile một cpp riêng |
| G6. Nạp lớp | Editor mới mở được project, có lớp probe đúng | Lớp/parent được quan sát | Dùng phiên Editor cũ |
| G7. Lệnh thành công/thất bại | R1 có đúng dữ kiện của A và B | Từng dòng step theo instance | Chỉ count cuối bằng 3 |
| G8. Cách ly và reset | Đối chứng không tự tăng; R2 khởi đầu 0 | Path đối chứng, log lượt mới | Trộn log hai lượt |
| G9. Cấu hình lỗi | R3 bị chặn, không chạy vòng lặp | CONFIG + BLOCKED đúng path | Bỏ qua warning |
| G10. Dữ kiện khác | R4 Capacity 1 có kết quả đúng | Bốn kết quả riêng | Chỉ thử lại cap 3 |

Người soạn bài chưa thực hiện G4 đến G10 trong Unreal. Khi nộp bài, để `NOT RUN` hoặc `CHƯA CHẠY` cho phép thử chưa làm. Không điền `PASS` dựa vào bảng kỳ vọng của tài liệu.

### 10.2. Phiếu đối chiếu expected và actual

Khối JSON sau là **artifact khởi đầu hoàn chỉnh của hồ sơ kiểm chứng**, không phải dữ liệu được thu từ Unreal và không phải trình kiểm thử tự động. Các giá trị `expected` suy ra từ fixture; `actual`, đường dẫn log và dấu thời gian chưa có thì để `null`, mảng hoặc đối tượng chứa kết quả để rỗng, trạng thái giữ `NOT RUN`. Không chép `expected` sang `actual` để lấp dữ liệu thiếu.

```json
{
  "artifact": "ModuleGallery_expected_vs_observed",
  "project": "ModuleGallery",
  "referenceEngine": "5.6",
  "observedEnvironment": {
    "engineInstall": null, "checkedAt": null, "sourceSnapshot": null
  },
  "build": {
    "target": "ModuleGalleryEditor", "platform": "Win64", "configuration": "Development",
    "expectedExitCode": 0, "actualExitCode": null, "newBuildLog": null,
    "editorClosedBeforeBuild": null, "status": "NOT RUN"
  },
  "load": {
    "expectedProject": "ModuleGallery.uproject",
    "expectedNativeParent": "AGalleryCounterProbe",
    "actualProject": null, "actualNativeParent": null, "status": "NOT RUN"
  },
  "stepColumns": ["step", "before", "applied", "after", "effectiveCapacity"],
  "runs": [
    {
      "id": "R1",
      "expected": {
        "A_Three": {
          "requestedCapacity": 3, "ready": true, "startCount": 0,
          "steps": [[1,0,true,1,3],[2,1,true,2,3],[3,2,true,3,3],[4,3,false,3,3]]
        },
        "B_Two": {
          "requestedCapacity": 2, "ready": true, "startCount": 0,
          "steps": [[1,0,true,1,2],[2,1,true,2,2],[3,2,false,2,2],[4,2,false,2,2]]
        },
        "Control_Base": {"requestedCapacity": 3, "ready": true, "count": 0, "stepCount": 0}
      },
      "actual": {
        "freshLog": null,
        "pathByLabel": {"A_Three": null, "B_Two": null, "Control_Base": null},
        "stepsByPath": {}, "controlCount": null, "controlStepCount": null
      },
      "status": "NOT RUN"
    },
    {
      "id": "R2_new_PIE",
      "expected": {
        "A_Three": {"startCount": 0, "applied": [true,true,true,false], "finalCount": 3},
        "B_Two": {"startCount": 0, "applied": [true,true,false,false], "finalCount": 2}
      },
      "actual": {"freshLog": null, "pathByLabel": {}, "stepsByPath": {}},
      "status": "NOT RUN"
    },
    {
      "id": "R2_reopen_project_and_level",
      "expected": {"sameSavedLevel": true, "sameSourceSnapshot": true, "A_start": 0, "B_start": 0, "A_final": 3, "B_final": 2},
      "actual": {"openedProject": null, "openedLevel": null, "freshLog": null, "pathByLabel": {}, "stepsByPath": {}},
      "status": "NOT RUN"
    },
    {
      "id": "R3_invalid_capacity",
      "expected": {
        "requestedCapacity": 0, "ready": false, "effectiveCapacity": 0, "count": 0,
        "markersInOrder": ["MC_CONFIG", "MC_PROBE_BLOCKED"], "stepCount": 0
      },
      "actual": {"freshLog": null, "objectPath": null, "markers": [], "state": null, "stepCount": null},
      "status": "NOT RUN"
    },
    {
      "id": "R4_capacity_one",
      "expected": {
        "requestedCapacity": 1, "ready": true, "startCount": 0,
        "steps": [[1,0,true,1,1],[2,1,false,1,1],[3,1,false,1,1],[4,1,false,1,1]]
      },
      "actual": {"freshLog": null, "objectPath": null, "steps": []},
      "status": "NOT RUN"
    }
  ],
  "gates": {
    "G1": "NOT RUN", "G2": "NOT RUN", "G3": "NOT RUN", "G4": "NOT RUN", "G5": "NOT RUN",
    "G6": "NOT RUN", "G7": "NOT RUN", "G8": "NOT RUN", "G9": "NOT RUN", "G10": "NOT RUN"
  },
  "firstFailedGate": null, "remainingIssue": null,
  "optionalGameTarget": {"status": "NOT RUN", "newBuildLog": null},
  "cookPackage": {"status": "OUT OF SCOPE", "executed": false}
}
```

Cách điền để một người khác tái kiểm được:

1. Ghi engine thực dùng, thời điểm và snapshot mã; lưu log build mới rồi ghi exit code thực. `expectedExitCode: 0` chỉ là điều kiện đạt, không thay cho `actualExitCode`.
2. Xác nhận đã đóng Editor trước build, mở lại đúng project/level và đúng native parent. Đường dẫn asset/instance thực phải lấy từ bản lab, không suy đoán từ Actor Label.
3. Với mỗi lượt riêng, ghi log mới, ánh xạ label sang object path rồi chép đủ từng dòng bước theo `stepColumns`. `stepsByPath` có key là path thực và value là các tuple cùng định dạng; không gộp A/B hoặc lượt PIE cũ/mới.
4. Đối chiếu `MC_READY`/`MC_PROBE_START` trước các bước của probe hợp lệ. R3 phải có CONFIG rồi BLOCKED cùng path và không có STEP; ghi trạng thái thật từ getter/quan sát debugger nếu đã kiểm, không coi việc thiếu log là bằng chứng count bằng 0.
5. Chỉ đổi một cổng thành `PASS` khi đã có bằng chứng tương ứng ở mục 10.1. Ghi `FAIL` và `firstFailedGate` nếu có dữ kiện trái hợp đồng; thiếu bằng chứng vẫn là `NOT RUN`, không phải PASS và cũng không tự động là lỗi thuật toán.
6. Ghi phép mở lại Editor/level riêng với lượt PIE mới; giữ Game target là kiểm thêm và cook/package ngoài phạm vi. Nếu một cổng trước thất bại, ghi vấn đề cùng bước tái hiện vào `remainingIssue`, không xác nhận các cổng sau chưa làm.

Ví dụ cách đánh giá trên giấy: R1 có count cuối đúng nhưng thiếu bước thứ tư thì G7 chưa đủ bằng chứng; R3 cap 0 có CONFIG + BLOCKED và không STEP là đường ngoại lệ dự kiến. Hai ví dụ này chỉ giải thích tiêu chí, không điền kết quả thực cho bất kỳ cổng nào.

### 10.3. Vì sao fixture được thiết kế như vậy?

- **Hai module, không plugin:** đủ để quan sát API export và dependency mà không thêm một lớp descriptor plugin không cần thiết.
- **Một Actor gốc, một probe:** logic đếm không chứa giả định “khởi động là tăng bốn lần”; hành vi thử nằm ở consumer.
- **Giới hạn nhỏ:** kết quả có thể đối chiếu bằng tay, nhìn rõ trường hợp đầy và không đầy.
- **Hai instance:** một biến static dùng nhầm sẽ dễ lộ hơn so với chỉ đặt một Actor.
- **Không Tick:** lỗi cấu hình/lớp không bị lẫn với tốc độ khung hình hoặc số frame.
- **Không mesh bắt buộc:** không cần tải tài sản hay giải quyết collision để chứng minh hợp đồng C++.
- **Build Editor và hành vi tách riêng:** lỗi build không được che bởi “Blueprint cũ vẫn mở được”; lỗi gameplay không được che bởi “compile xanh”.

## 11. Lỗi thường gặp và cách sửa

Khi có lỗi, trước tiên ghi: target/config đang build, tệp đầu tiên bị báo, và thông báo nguyên nhân đầu tiên có ý nghĩa. Một lỗi UHT có thể làm xuất hiện hàng loạt lỗi C++ phía sau; không sửa từng lỗi dây chuyền như các sự cố độc lập.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả cần kiểm | Cách sửa có phạm vi |
|---|---|---|
| UBT không tìm rule module mới | Thư mục, Build.cs hoặc lớp rule lệch tên làm module không được nhận đúng | Đối chiếu mục 3: `ExhibitRuntime/ExhibitRuntime.Build.cs`, lớp và constructor đều `ExhibitRuntime`; sửa tên lệch thay vì đổi tên Actor |
| Source mới không có trong cây IDE | Project files chưa refresh hoặc đang mở solution khác; cây IDE không phản ánh đúng bản mã | Refresh từ đúng `.uproject`, kiểm đường dẫn; sau đó vẫn build bằng rule Unreal, không coi việc hiện tệp là build đã qua |
| Consumer không tìm thấy `ExhibitCounter.h` | Thiếu dependency hoặc header đặt sai phía; compiler không thấy giao diện cần dùng | Đặt header tại `ExhibitRuntime/Public`, thêm `ExhibitRuntime` vào public dependency của `ModuleGallery` vì header probe kế thừa lớp gốc |
| Chỉ chạy khi include Private bằng đường dẫn tương đối | Consumer xuyên ranh giới nội bộ, gắn chặt với bố cục implementation của module khác | Bỏ include vào Private; đưa hợp đồng thực sự cần công khai về Public có chủ đích và dùng dependency thay đường dẫn vòng |
| Lỗi liên quan generated include | Sai tên hoặc có include phía sau generated header; reflection không được xử lý đúng | Sửa header gốc thành `ExhibitCounter.generated.h` ở cuối danh sách include; không tự viết hay sửa tệp UHT sinh |
| `UCLASS`/`GENERATED_BODY` không được nhận đúng | Có thể thiếu include, đặt macro sai cấu trúc hoặc lỗi cú pháp trước đó, dẫn tới lỗi dây chuyền | Đọc lỗi UHT đầu tiên; đối chiếu include, `UCLASS` trước khai báo lớp, `GENERATED_BODY()` đầu thân lớp như mục 5.1 rồi build lại |
| Definition không khớp declaration | Lệch tên lớp, tham số, kiểu trả về hoặc `const` khiến definition không hiện thực đúng hàm | Đặt prototype cạnh definition; chẳng hạn giữ `int32 AExhibitCounter::GetAcceptedCount() const`, không thêm dependency để chữa chữ ký |
| Linker không giải quyết symbol lớp gốc | Có thể thiếu definition, dependency, export hoặc dùng binary sai; compile một tệp chưa bảo đảm link xuyên module | Kiểm definition ở cpp, rule consumer, `EXHIBITRUNTIME_API` và target/bản build mới; sửa từng giả thuyết có bằng chứng, không quy hết cho API macro |
| Lớp gốc dùng API macro của primary | Sao chép macro nhầm chủ sở hữu làm import/export không còn đúng hợp đồng module | Dùng `EXHIBITRUNTIME_API` cho `AExhibitCounter`, `MODULEGALLERY_API` cho probe; không tự định nghĩa macro để giấu lỗi |
| Editor qua nhưng Game lỗi vì `UnrealEd` | Runtime module kéo mã chỉ dành cho Editor nên kết quả Editor không đại diện Game target | Bỏ dependency Editor không thuộc fixture; nếu cần công cụ thực sự, tách module Editor phụ thuộc runtime một chiều, rồi kiểm riêng target tương ứng |
| Editor mở nhưng chưa thấy lớp probe | Build nhầm target/project hoặc phiên cũ chưa nạp binary mới; mở được Editor chưa chứng minh nạp lớp mới | Xác nhận log build mới thành công, đóng/mở đúng project và kiểm parent native `AGalleryCounterProbe` trước khi đánh giá level |
| PIE không có `MC_STEP` | Có thể đặt Actor gốc, sai level, cấu hình bị chặn hoặc filter sai; không đủ cơ sở kết luận module lỗi | Kiểm lớp instance và các dấu `MC_READY`/`MC_CONFIG`/`MC_PROBE_BLOCKED` cùng path; Actor gốc không phát bốn lệnh và không cần thêm Tick |
| Count của B khởi đầu khác 0 | State dùng chung, lệnh ngoài fixture hoặc nhầm object path có thể làm mất cách ly giữa các quầy | Kiểm `AcceptedCount` là thành viên instance không static, ánh xạ path của B, đọc log START và kiểm nguồn gọi trước khi sửa thuật toán |
| Cap 0 vẫn tăng | Thiếu guard readiness trước phép cộng hoặc đang quan sát mã cũ; bất biến cấu hình lỗi bị vi phạm | Đối chiếu nhánh return ở `BeginPlay` và `TryAddOne`, build đúng bản rồi chạy lượt mới; không clamp 0 thành 1 để che nhánh lỗi |
| Editor không thấy vật thể | Actor chỉ có `SceneRoot`, không có mesh nên không có hình học để nhìn; đây chưa phải lỗi module | Chọn Actor trong Outliner và kiểm lớp/log; nếu cần, thêm hình minh họa riêng mà không thêm nguồn gọi đếm |
| Đổi Capacity nhưng effective cap không đổi ngay | Fixture chốt cấu hình ở `BeginPlay`, không cung cấp cơ chế cập nhật cap động | Dừng PIE, chỉnh cấu hình instance và mở lượt mới; không tuyên bố hỗ trợ thay cap giữa phiên |
| Một cấu hình build không lộ lỗi export | Kiểu liên kết modular/monolithic khác nhau nên thiếu export có thể không biểu hiện giống nhau | Không suy ra API macro là thừa từ một lượt build; giữ macro đúng và kiểm ranh giới qua target modular phù hợp |

Không cần cố tình phá cấu hình máy, xóa binary hàng loạt hoặc sửa code engine để luyện đọc lỗi. Có thể dùng phân tích trên giấy hoặc một bản lab riêng có lịch sử thay đổi để kiểm một giả thuyết mỗi lần.

### Một quy trình chẩn đoán tối thiểu

1. Phân loại: rule/descriptor, UHT, compiler, linker, load hay hành vi.
2. Giữ nguyên đầu vào đang tái hiện; chép nguyên lỗi liên quan thay vì nhớ lại đại ý.
3. Kiểm một quan hệ nhỏ nhất: tên, include, dependency hoặc chữ ký.
4. Sửa đúng một nguyên nhân có bằng chứng.
5. Build lại đúng target; chỉ mở PIE khi cổng build/load đã qua.
6. Ghi kết quả mới riêng với kết quả cũ. Nếu thất bại, thu hẹp tiếp, không đổi đồng thời kiến trúc lẫn thuật toán.

## 12. Bài thực hành

Không xem phần đối chiếu trước khi giải. Mỗi bài dưới đây có dữ kiện riêng; không cộng dồn trạng thái giữa các câu.

### Bài 1. Chọn tên đúng ở các lớp cấu hình

Một project thử tên `GardenLab` có primary module cùng tên. Bạn muốn thêm runtime module `VisitorRuntime` chứa lớp `AVisitorCounter` trong `VisitorCounter.h`.

Hãy viết:

1. Đường dẫn Build.cs của module mới, tên lớp rule và constructor tương ứng.
2. Module argument của `IMPLEMENT_MODULE`.
3. API macro của `AVisitorCounter`.
4. Tên generated header và vị trí của include đó.
5. Một trường `Name` đúng trong Modules entry.

Một bạn đề xuất giữ tên tệp `VisitorRuntime.Build.cs` nhưng đặt lớp rule là `VisitorCounter` vì “nó là lớp chính”. Hãy chỉ ra điều không nhất quán, không sửa bằng cách đổi tên Actor.

### Bài 2. Public hay Private dependency?

Xét hai phương án độc lập của module `ShowcaseUI`:

- A: `Public/CounterPresenter.h` include `ExhibitCounter.h` và khai báo một lớp kế thừa `AExhibitCounter`.
- B: public header chỉ có một hàm không dùng kiểu của ExhibitRuntime; duy nhất `Private/CounterPresenter.cpp` include `ExhibitCounter.h` và gọi API của Actor đó.

Trong mỗi phương án, nên đặt `ExhibitRuntime` ở danh sách dependency nào? Vì sao một biến `private:` trong C++ không quyết định được câu trả lời cho A?

### Bài 3. Tính trạng thái, có cả nhánh chặn

Dùng nguyên thuật toán `AExhibitCounter`. Mỗi ca bắt đầu ở một `BeginPlay` mới:

- C1: Capacity 4, có đúng bốn lần `TryAddOne`.
- C2: Capacity 1, có đúng bốn lần `TryAddOne`.
- C3: Capacity 9, một người gọi native cố gọi `TryAddOne` hai lần, dù không dùng probe.

Ghi readiness, effective capacity, kết quả từng lệnh và count cuối. Với C3, nêu vì sao cả việc chặn ở probe và việc chặn trong lớp gốc đều có giá trị.

### Bài 4. Hai lỗi không cùng giai đoạn

Header khai báo:

```cpp
int32 GetAcceptedCount() const;
```

Source viết:

```cpp
int32 AExhibitCounter::GetAcceptedCount()
{
    return AcceptedCount;
}
```

Ngoài ra, một người thêm `#include "Components/SceneComponent.h"` **sau** `ExhibitCounter.generated.h` trong header.

Hãy sửa từng lỗi tại tệp nguồn đúng, giải thích vì sao không sửa generated.h và vì sao lỗi chữ ký không được giải quyết bằng thêm dependency.

### Bài 5. Runtime không phải Editor

Một thay đổi yêu cầu hiển thị cửa sổ quản trị trong Editor và tái sử dụng lớp đếm trong game đã đóng gói. Người thực hiện đề xuất thêm `UnrealEd` làm public dependency của `ExhibitRuntime` cho nhanh.

Hãy phân chia trách nhiệm ở mức thiết kế: phần nào nên ở runtime, phần nào cần một module Editor riêng nếu thực sự triển khai? Vẽ chiều dependency hợp lý. Không cần viết plugin hay mã Slate. Nêu giới hạn của kết luận “Editor build được nên game cũng được”.

### Bài 6. Đọc bằng chứng trước khi kết luận

Một phiếu ghi như sau:

```text
- Editor đang mở từ trước khi thêm module.
- IDE không còn gạch đỏ.
- Chưa có log build mới.
- Trong level có một AExhibitCounter gốc, Capacity 3.
- Không thấy MC_STEP.
- Người viết kết luận: module load lỗi và phải thêm Tick.
```

Hãy chỉ ra ít nhất bốn kết luận/thiếu sót trong phiếu. Viết thứ tự kiểm tra tiếp theo mà không thêm Tick, không thay thuật toán và không xóa tài sản.

### Đối chiếu bài tập

<details>
<summary>Mở sau khi đã tự giải 6 bài</summary>

**Bài 1**

- `Source/VisitorRuntime/VisitorRuntime.Build.cs`.
- Lớp `VisitorRuntime : ModuleRules`; constructor `VisitorRuntime(ReadOnlyTargetRules Target) : base(Target)`.
- Entry dùng `VisitorRuntime` làm module argument.
- Lớp dùng `VISITORRUNTIME_API`.
- Header include `VisitorCounter.generated.h` cuối cùng trong danh sách include.
- Descriptor có `"Name": "VisitorRuntime"`, loại Runtime trong ca này.

Tên rule phải khớp tên module để hệ build nhận diện nhất quán. Tên Actor không bắt buộc trùng tên module và không phải lý do đặt lại rule thành VisitorCounter.

**Bài 2**

A dùng Public dependency vì giao diện công khai của ShowcaseUI cần kiểu từ ExhibitRuntime để được biên dịch bởi bên tiêu thụ. B dùng Private dependency theo dữ kiện đã cho vì nhu cầu nằm trong implementation. C++ `private:` điều khiển thành viên, không thay đổi việc public header phải có đủ kiểu/base class và module cần thiết.

**Bài 3**

| Ca | Ready | Effective | Kết quả lệnh | Count cuối |
|---|---|---:|---|---:|
| C1 | true | 4 | true, true, true, true | 4 |
| C2 | true | 1 | true, false, false, false | 1 |
| C3 | false | 0 | false, false | 0 |

C1 đã chạm đầy ở lệnh thứ tư nhưng chưa thử một lệnh bị từ chối do đầy; cần lệnh thứ năm để quan sát nhánh đó. C3 chứng minh lớp gốc bảo vệ bất biến ngay cả khi người gọi không dùng probe. Probe dừng sớm giúp dấu vết rõ hơn, nhưng không phải lớp bảo vệ duy nhất của dữ liệu.

**Bài 4**

Thêm `const` vào definition để khớp prototype:

```cpp
int32 AExhibitCounter::GetAcceptedCount() const
{
    return AcceptedCount;
}
```

Với component, chuyển include cần thiết lên trước generated.h, hoặc giữ forward declaration trong header và include đầy đủ trong cpp như fixture. Không chỉnh generated.h vì đó là sản phẩm UHT, có thể được sinh lại. Dependency giúp module truy cập mã; nó không biến hai chữ ký hàm khác nhau thành một.

**Bài 5**

Giữ thuật toán đếm và Actor sử dụng trong game ở ExhibitRuntime. Công cụ/cửa sổ Editor, nếu triển khai, thuộc một module có phạm vi Editor và phụ thuộc runtime khi cần:

```text
EditorToolModule -> ExhibitRuntime -> Core/CoreUObject/Engine
```

Không tạo chiều ExhibitRuntime -> EditorToolModule. Game target không nên bị buộc kéo mã UnrealEd. Editor build thành công chỉ xác nhận target/cấu hình đó; không chứng minh cook, package hay khả năng chạy game trên mọi nền tảng.

**Bài 6**

Các điểm chính:

1. IDE hết gạch đỏ không thay bằng build UBT.
2. Phiên Editor cũ chưa chứng minh nạp được thay đổi module/lớp mới.
3. Actor gốc không có vòng lặp probe nên không có MC_STEP là điều có thể đúng.
4. Chưa phân biệt log filter, map đang chơi, cấu hình và subclass.
5. Thêm Tick không giải quyết bằng chứng thiếu ở rule/build/load.
6. Chưa có cơ sở để kết luận module load lỗi.

Thứ tự hợp lý: kiểm tệp/rule/descriptor và lớp đặt trong level; đóng Editor, refresh project files, build Editor target; đọc log mới; mở lại đúng project; xác nhận parent probe; tạo ca R1 với hai instance; lọc MC_ và ghi nhận dữ liệu theo object path. Không cần xóa asset hay sửa thuật toán trước các bước này.

</details>

## 13. Câu hỏi tự kiểm tra

Trả lời ngắn trước khi mở đáp án:

1. Tạo folder Public có tự export mọi hàm không?
2. `EXHIBITRUNTIME_API` có tự đưa ExhibitRuntime vào dependency của consumer không?
3. Source module nằm trong solution có đủ chứng minh UBT build nó không?
4. Hai Actor cùng lớp có tự dùng chung AcceptedCount trong fixture không?
5. Vì sao BeginPlay của probe gọi Super trước khi kiểm readiness?
6. Một log count cuối bằng 3 chứng minh được những nhánh nào, và chưa đủ cho điều gì?
7. Vì sao Capacity 8 với bốn lệnh chưa thử được nhánh đầy?
8. Vì sao đánh dấu getter pure nhưng để nó tăng state là thiết kế sai cho ca này?

<details>
<summary>Đáp án tự kiểm tra</summary>

1. Không. Cần phân biệt giao diện header, quyền truy cập C++, API export và rule module.
2. Không. API macro và Build.cs giải quyết hai phần khác nhau của hợp đồng xuyên module.
3. Không. Cần rule, target và log build của đúng cấu hình; solution chỉ là biểu diễn cho IDE.
4. Không. AcceptedCount là thành viên instance, không static. Hai instance có dữ liệu riêng.
5. Để phần BeginPlay của AExhibitCounter khởi tạo cấu hình và state cho chính instance trước khi probe truy vấn/gọi lệnh.
6. Nó cho biết một quan sát cuối của một instance tại một lượt. Chưa chứng minh lệnh thứ tư bị từ chối, cấu hình sai bị chặn, reset hoặc cách ly hai instance.
7. Vì sau bốn lần tăng từ 0 mới tới 4, còn dưới 8. Không có yêu cầu nào bị chặn do đầy.
8. Query cần không có tác dụng phụ ở đây. Cơ chế đánh giá pure node không phải nguồn sự kiện tương tác đáng tin cậy để tăng đếm đúng số lần.

</details>

## 14. Checklist nghiệm thu

- [ ] Đang dùng project lab C++ đúng tên và ghi rõ engine thực tế.
- [ ] Bộ tên ExhibitRuntime trong folder, Build.cs, rule, entry và descriptor khớp nhau.
- [ ] Primary entry do template tạo được giữ, không có primary entry thứ hai.
- [ ] Các khối JSON/C# được hợp nhất có phạm vi, không xóa thiết lập template cần dùng.
- [ ] Header gốc và consumer có generated.h đúng tên, ở cuối danh sách include.
- [ ] Header tự include base class cần thiết; cpp include header tương ứng trước.
- [ ] Hai lớp dùng API macro của đúng module sở hữu.
- [ ] Dependency một chiều; không lấy header Private của module khác.
- [ ] Capacity là cấu hình, state được reset và bảo vệ trong lớp gốc.
- [ ] Editor target có log build mới, hoặc trạng thái còn ghi rõ NOT RUN.
- [ ] Đã mở lại đúng project và kiểm native parent trước khi đánh giá PIE.
- [ ] R1 được ghi từng instance/từng step, không chỉ ghi tổng.
- [ ] R2 phân biệt lượt mới với log cũ; có ghi riêng nếu đã kiểm mở lại.
- [ ] R3 cấu hình 0 bị chặn; R4 cấu hình 1 có kết quả đúng.
- [ ] Không đánh đồng build Editor, Game target, cook/package và runtime.
- [ ] Phiếu bàn giao chỉ đánh PASS cho việc thực sự có bằng chứng.

Điểm cần mang sang bài tiếp theo là một chuỗi trách nhiệm rõ: **Target chọn sản phẩm; module xác lập ranh giới mã; header công bố hợp đồng; source hiện thực; phép thử chứng minh hành vi trong một môi trường cụ thể.** Không lớp nào trong chuỗi đó có thể thay thế hoàn toàn lớp còn lại.

## 15. Tài liệu tham khảo

Các liên kết dưới đây cố định ngữ cảnh tài liệu **UE 5.6** dùng cho bài. Khi sử dụng engine khác, kiểm lại tài liệu cùng phiên bản và rule mà template phiên bản đó tạo ra. Không ghép hướng dẫn cấu hình INI cũ của một đời Unreal khác vào fixture này.

- [Unreal Engine Modules](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-modules?application_version=5.6): cấu trúc module, dependency và quan hệ với hệ build.
- [Creating a Gameplay Module](https://dev.epicgames.com/documentation/unreal-engine/how-to-make-a-gameplay-module-in-unreal-engine?application_version=5.6): quy trình thêm runtime module và implementation mặc định.
- [Module API Specifiers](https://dev.epicgames.com/documentation/en-us/unreal-engine/module-api-specifiers-in-unreal-engine?application_version=5.6): export/import và khác biệt modular/monolithic.
- [Include What You Use](https://dev.epicgames.com/documentation/en-us/unreal-engine/include-what-you-use-iwyu-for-unreal-engine-programming?application_version=5.6): nguyên tắc include để không phụ thuộc ngầm PCH.
- [Target Reference](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-build-tool-target-reference?application_version=5.6): ý nghĩa target và các rule liên quan.
