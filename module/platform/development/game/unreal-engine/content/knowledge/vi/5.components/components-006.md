# Tạo Component trong C++ và so sánh với thêm Component khi đang chơi

> **Trọng tâm bài học:** Chọn đúng đường tạo Component bằng cách phân biệt cấu trúc mặc định của class với object chỉ cần trong một phiên chơi. **Nguyên tắc cốt lõi:** Tách tạo object, ownership, attachment, instance entry và registration; cấu hình trước khi đăng ký, kiểm kết quả rồi gỡ đúng phần do owner tạo, không lấy một con trỏ hợp lệ làm bằng chứng scene đã sẵn sàng.

## Mục tiêu học tập

1. Chọn `CreateDefaultSubobject` cho phần cấu trúc mặc định của Actor và `NewObject` cho nhu cầu phát sinh khi chơi.
2. Tách bốn việc: tạo object, xác định Actor sở hữu, thiết lập attachment và đăng ký vào World.
3. Chuẩn bị cấu hình cần thiết trước `RegisterComponent`, thay vì sửa bù sau khi các hook của Component đã được thực thi.
4. Giải thích giới hạn của `AddInstanceComponent`, `Activate`, `UPROPERTY` và `Transient` mà không coi chúng là các lệnh tương đương.
5. Tạo, gọi lại và gỡ một marker trên đúng instance; chứng minh không sinh thêm marker do yêu cầu lặp.
6. Ghi riêng kết quả mong muốn, quan sát thực tế và điều chưa kiểm tra.

Một bệ trưng bày luôn cần chân đế và một mốc để đặt nhãn. Tuy nhiên, khối đánh dấu đang được xem trước chỉ cần tồn tại khi người dùng yêu cầu. Nếu tạo cả hai theo cùng một cách, bạn dễ có một Component runtime không được đăng ký, hoặc một Component đáng lẽ tạm thời lại bị coi là cấu trúc mặc định của mọi instance.

Bài học dùng sản phẩm nhỏ **PreviewBench** để so sánh hai quyết định: khai báo cấu trúc ổn định bằng C++, và tạo một Component tạm trong một phiên chơi. Toàn bộ số liệu, bảng kết quả và log bên dưới là **đặc tả dự kiến của ví dụ**, không phải báo cáo đã build hoặc chạy Unreal Engine.

## 1. Bối cảnh và điều kiện thực hành

### 1.1. Phạm vi

Bàn thử hướng tới UE 5.6, C++, một người chơi, game thread, một map thử riêng. Không có replication, physics simulation, collision, tải bất đồng bộ, pooling hoặc lưu tiến trình. Đây không phải ví dụ tạo công cụ Editor.

Các trang khái niệm Epic được chọn ở UE 5.6. Một số trang API có nội dung đọc được ở 5.5 hoặc bản hiện hành; các phần liên quan sẽ ghi rõ. Khi triển khai, đối chiếu khai báo trong header của **bản engine đang build**, không thay phiên bản dự án chỉ để khớp đường dẫn tài liệu.

### 1.2. Chuẩn bị

- Tạo dự án C++ thử riêng, ví dụ tên module `PreviewBenchLab`.
- Có toolchain C++ tương thích với bản engine của dự án.
- Tạo map `/Game/PreviewBench/L_PreviewBench`.
- Dùng Cube có kích thước gốc 100 × 100 × 100 cm, pivot ở tâm; kiểm lại kích thước nếu dùng mesh khác.
- Chỉ dùng asset bạn có quyền sử dụng. Có thể dùng Basic Shapes Cube của engine để tập, không sửa trực tiếp asset engine.
- Mã ví dụ dùng macro `PREVIEWBENCHLAB_API`. Nếu module của bạn có tên khác, giữ macro export mà công cụ tạo class của dự án cung cấp.
- Các module nền tảng `Core`, `CoreUObject` và `Engine` phải có trong dependency của module chứa hai class. Không thêm dependency Editor vào module runtime cho bài này.

Thực hiện thay đổi cấu trúc class trên bản thử. Nếu Editor đang giữ Blueprint cũ sau khi đổi subobject hoặc UPROPERTY, dừng phiên chơi, lưu công việc, đóng Editor và build lại theo quy trình dự án trước khi kết luận code runtime sai.

## 2. Hai đường tạo trả lời hai câu hỏi khác nhau

### 2.1. Cấu trúc có sẵn của một class

`CreateDefaultSubobject<T>` được dùng trong constructor để khai báo subobject mặc định. Trong PreviewBench, cả ba thành phần sau đều thuộc cấu trúc cơ bản:

- `SceneRoot`: mốc Transform của Actor.
- `BaseMesh`: phần chân đế nhìn thấy.
- `PreviewAnchor`: điểm đặt marker tương đối với bệ.

Mỗi Actor instance có các Component instance của nó; không dùng một con trỏ `static` để chia sẻ `BaseMesh` giữa nhiều Actor. Hai bệ có thể cùng dùng một mesh **asset**, nhưng không vì thế mà cùng sở hữu một `UStaticMeshComponent`.

Constructor còn tham gia tạo default/template và các đường khởi tạo của hệ thống object. Không lấy số lần constructor chạy làm số lượng bệ đang chơi. Giữ constructor cho cấu trúc và mặc định, không bắt đầu một phiên gameplay trong đó. Quy tắc tạo UObject được giải thích trong [Objects của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6).

### 2.2. Nhu cầu chỉ xuất hiện ở một thời điểm

`NewObject<T>` tạo một UObject instance theo yêu cầu. Marker xem trước trong ví dụ không cần có trong mọi bệ ngay từ đầu, nên được tạo khi có lệnh bật.

Có con trỏ hợp lệ **chưa đồng nghĩa** Component đã tham gia scene, đã có attachment mong muốn, đang hiển thị, đang tick hoặc sẽ được lưu. Người gọi phải hoàn thành hợp đồng còn lại.

| Câu hỏi | Native default subobject | Component được tạo khi chơi trong ví dụ |
|---|---|---|
| Tại sao tồn tại? | Là phần cấu trúc của class bệ | Có yêu cầu xem trước ở instance cụ thể |
| Nơi tạo | Constructor của Actor | Hàm runtime của chính Actor |
| API tạo | `CreateDefaultSubobject` | `NewObject` |
| Tên | Tên subobject ổn định trong class | Cho engine sinh tên object; không lấy tên làm ID nghiệp vụ |
| Attachment | Khai báo từ constructor | Thiết lập khi Component còn chưa registered |
| Đăng ký | Theo đường tạo/khởi tạo Actor của engine | Hàm tạo chủ động gọi `RegisterComponent` |
| Tham chiếu giữ lại | Field của Actor | Field runtime có `UPROPERTY(Transient)` |
| Khi gỡ xem trước | Không xóa ba thành phần nền | Chỉ gỡ marker runtime đã tạo |
| Sau phiên mới | Ba thành phần nền vẫn là cấu trúc của class | Bắt đầu không có marker; phải có yêu cầu mới |

Bảng này mô tả **thiết kế PreviewBench**, không phủ nhận việc công cụ Editor có thể cố ý thêm, serialize và lưu instance Component bằng một quy trình khác.

### 2.3. “Thêm Component khi đang chơi” không phải tên một API duy nhất

Trong Blueprint có các node thêm Component; một số API Actor cấp cao còn xử lý việc tạo, ownership, attachment hoặc hoàn tất bước tạo theo tùy chọn. Đừng ghép thêm `RegisterComponent`, `OnComponentCreated` hoặc `BeginPlay` một cách máy móc vào mọi node.

Bài chọn đường native rõ ràng `NewObject → cấu hình → đăng ký` để nhìn được trách nhiệm. Nếu đổi sang một API cấp cao, đọc hợp đồng API đó và bỏ các bước nó đã thực hiện. Không dùng một nửa đường cấp cao cộng một nửa công thức từ tutorial khác.

## 3. Tách các quan hệ trước khi viết code

### 3.1. Outer và Actor sở hữu

Marker được tạo bằng `NewObject<UPreviewMarkerComponent>(this, ...)` trong Actor. `this` là Actor bệ, không phải GameInstance, asset, World hoặc một Component tùy ý.

Outer không đồng nghĩa với một dây attachment. Có Actor sở hữu đúng không tự khiến marker nằm trên `PreviewAnchor`.

Không gọi `AddOwnedComponent` như một cách sửa mọi trường hợp chọn sai Outer. Chọn đúng chủ sở hữu ngay từ đầu, rồi dùng đường đăng ký phù hợp.

### 3.2. Attachment là quan hệ không gian

`SetupAttachment` ghi parent/socket mong muốn khi Component chưa được đăng ký; Epic khuyên dùng nó thay cho thao tác attach tức thời ở trạng thái đó. Sau khi Component đã registered, nhu cầu đổi parent thường đi qua `AttachToComponent` với rule cụ thể. Xem [SetupAttachment, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent/SetupAttachment?application_version=5.5).

Trong bài:

```text
APreviewBench
└─ SceneRoot
   ├─ BaseMesh
   └─ PreviewAnchor
      └─ RuntimePreview       chỉ xuất hiện trong phiên khi được yêu cầu
```

Marker gắn vào `PreviewAnchor`, không gắn vào `BaseMesh`. Nhờ vậy Scale không đều của chân đế không vô tình kéo giãn marker.

### 3.3. Register là đưa Component vào hoạt động với World

`RegisterComponent` tạo các trạng thái render/physics liên quan và đưa Component vào hệ thống của Actor nếu cần. Tài liệu [RegisterComponent hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UActorComponent/RegisterComponent) nêu rõ bước này; kiểm khai báo tương ứng trên engine của bạn.

Marker chưa registered có thể là UObject hợp lệ, có mesh đã gán và có dữ liệu attachment, nhưng bạn chưa có bằng chứng nó được render. Ngược lại, registered cũng không bảo đảm nhìn thấy: mesh có thể rỗng, visibility sai hoặc nằm ngoài góc nhìn.

### 3.4. InstanceComponents không phải một lệnh “làm xong mọi việc”

`AddInstanceComponent` đưa Component vào danh sách instance Component của Actor. `RemoveInstanceComponent` gỡ mục đó khỏi danh sách. Đây là chức năng riêng được liệt kê trong [API AActor 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5).

Trong ví dụ, gọi hai hàm này để quản lý rõ marker runtime do bệ thêm vào. Chúng không thay thế:

- `SetupAttachment` để chọn parent;
- `RegisterComponent` để đăng ký;
- `DestroyComponent` để kết thúc Component;
- hệ thống SaveGame để lưu tiến trình;
- quyết định serialize thay đổi vào asset hoặc map.

Không kết luận “đã AddInstanceComponent nên đóng Editor mở lại chắc chắn còn”. Bàn thử cố ý coi marker là dữ liệu phiên.

### 3.5. Tham chiếu không cấp quyền sử dụng vô hạn

Actor giữ marker qua `UPROPERTY(Transient) TObjectPtr<...>`. Tham chiếu có theo dõi GC không biến một Component đang bị hủy thành đối tượng được phép gọi tiếp. Hàm đọc vẫn kiểm hợp lệ và trạng thái theo hợp đồng.

Trong code dưới đây, field cũng là “tay cầm” để Actor gỡ đúng marker của mình, thay vì tìm tất cả StaticMeshComponent rồi xóa hết. Lựa chọn pointer được giải thích trong [Object Pointers UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

## 4. Chọn thời điểm cấu hình và quản lý trạng thái

### 4.1. Cấu hình trước registration

Một Component được đăng ký có thể chạy các hook của nó. Component thêm sau khi Actor đã bắt đầu chơi còn có đường khởi tạo/BeginPlay tương ứng; đừng giả định toàn bộ thời gian giữa `NewObject` và `RegisterComponent` là “đối tượng chưa ai đọc”.

Vì vậy thứ tự trong bài là:

1. Kiểm Actor đang nhận lệnh.
2. Kiểm mesh, anchor và invariant không có marker khác.
3. Tạo Component với đúng Outer.
4. Gán mesh, relative transform và trạng thái hiển thị.
5. Khai báo attachment khi chưa registered.
6. Ghi tham chiếu và bookkeeping do Actor quản lý.
7. Register.
8. Kiểm kết quả rồi mới tính một lần tạo thành công.

Không tự gọi `BeginPlay` sau đó. Xem điều kiện vòng đời tại [UActorComponent::BeginPlay, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/BeginPlay?application_version=5.5).

### 4.2. Active khác visible, registered khác tick

Marker chỉ hiển thị một hình tĩnh. Nó không cần Tick, không có timer, không chạy logic theo `Activate`. Class marker đặt mặc định auto-activation tắt ngay trong constructor.

Đừng dùng `SetAutoActivate` như công tắc runtime. Tài liệu API ghi đây là thiết lập chỉ an toàn trong construction; đổi ý định hoạt động khi chơi cần API hoạt động của **class Component cụ thể**. Xem [SetAutoActivate](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/SetAutoActivate?application_version=5.5).

Marker có thể registered, không active theo cơ chế ActorComponent, nhưng vẫn render vì visibility và mesh cho phép. Với audio, particle hoặc custom Component, ý nghĩa activation có thể khác; không suy rộng từ StaticMesh của bài.

### 4.3. Lệnh có tính hội tụ

Hàm `SetPreviewPresent(true)` yêu cầu trạng thái “có một marker”, không yêu cầu “tạo thêm một marker”.

- Đang không có: tạo một.
- Đã có đúng một, đúng owner/parent và registered: giữ nguyên.
- Có tham chiếu nhưng invariant không đúng: trả lỗi, không tạo bản thứ hai để che lỗi.
- Tắt hai lần: lần thứ hai vẫn thành công nhưng không tăng bộ đếm gỡ.
- Sau khi bệ đóng: không nhận lệnh mới.

Đây là hợp đồng của ví dụ, không phải hành vi tự động của `NewObject`.

```mermaid
flowchart TD
    A["Nhận lệnh SetPreviewPresent"] --> B{"Actor đã chơi và chưa đóng?"}
    B -- Không --> X["Từ chối, không tạo"]
    B -- Có --> C{"Có thao tác đang thực hiện?"}
    C -- Có --> X
    C -- Không --> D{"Yêu cầu có marker?"}
    D -- Không --> E["Gỡ đúng ref do Actor sở hữu"]
    E --> F["Xóa tay cầm trước callback, dọn instance entry"]
    F --> G["DestroyComponent và kiểm bộ đếm"]
    D -- Có --> H{"Đã có marker đúng hợp đồng?"}
    H -- Có --> I["Giữ nguyên, không tăng số lần tạo"]
    H -- Không --> J{"Dữ liệu và invariant hợp lệ?"}
    J -- Không --> X
    J -- Có --> K["NewObject với Actor làm Outer"]
    K --> L["Cấu hình và SetupAttachment trước register"]
    L --> M["Lưu ref, AddInstanceComponent, Register"]
    M --> N{"Đăng ký thành công?"}
    N -- Không --> O["Dọn phần vừa tạo và báo lỗi"]
    N -- Có --> P["Tăng bộ đếm, đọc world và instance entry"]
```

## 5. Sản phẩm mẫu: đặc tả PreviewBench

### 5.1. Bố cục

Class native `APreviewBench` có ba subobject nền. Blueprint con `BP_PreviewBench` chỉ gán `CubeMesh`; không thêm Component hoặc logic tạo marker vào Construction Script.

| Thành phần | Relative Location cm | Relative Rotation | Relative Scale | Chức năng |
|---|---:|---:|---:|---|
| SceneRoot | (0, 0, 0) | (0, 0, 0) | (1, 1, 1) | Root |
| BaseMesh | (0, 0, 10) | (0, 0, 0) | (2, 2, 0.2) | Chân đế 200 × 200 × 20 cm |
| PreviewAnchor | (0, 0, 120) | (0, 0, 0) | (1, 1, 1) | Mốc marker |
| RuntimePreview | (0, 0, 0) so với anchor | (0, 0, 0) | (0.25, 0.25, 0.25) | Cube xem trước 25 cm |

Đặt hai Actor:

- `Bench_A`: World Location (0, 0, 0).
- `Bench_B`: World Location (400, 0, 0).
- Cả hai có Rotation bằng 0, Scale bằng 1 và không attach vào Actor khác.
- Không bật physics; không thêm collision cho các Component của fixture.

Suy ra khi bật A:

- Tâm marker: (0, 0, 120).
- Nửa cạnh: 12.5 cm.
- Đáy marker: Z = 107.5 cm.
- Mặt trên chân đế: Z = 20 cm.
- Khoảng hở đứng: 107.5 − 20 = 87.5 cm.

Marker được thiết kế lơ lửng để dễ phân biệt với chân đế, không phải vật đang đặt trên một bề mặt vật lý.

### 5.2. Hợp đồng

1. Mỗi bệ có không quá một marker do API này tạo.
2. Bật lặp không cấp phát thêm.
3. Gỡ marker không thay mesh asset, không hủy root, base hoặc anchor.
4. Thao tác A không thay trạng thái B.
5. Marker runtime không được coi là thay đổi đã lưu vào Blueprint/map.
6. Lệnh tạo khi thiếu mesh phải thất bại trước khi có Component mới.
7. Khi kết thúc bệ, đóng đường nhận lệnh trước khi dọn marker.
8. Kết quả thực tế phải được ghi từ đúng World và đúng Actor trong phiên.

### 5.3. Đầu ra cần bàn giao

- Bốn file C++ hoàn chỉnh ở phần dưới.
- `BP_PreviewBench` và `L_PreviewBench` trong dự án thử.
- Log từng bước, ảnh đối chiếu đúng A/B và một bảng ghi kết quả.
- Một lượt mới sau khi Stop PIE cho thấy không tự mang marker từ phiên trước.
- Danh sách điều chưa chạy: build, PIE, phiên mới và packaged build phải được ghi riêng.

Đây là yêu cầu đầu ra để người học thực hiện. Bài không khẳng định các file hoặc kết quả ấy đã tồn tại trong dự án của bạn.

## 6. Viết class Component có mặc định rõ ràng

Class marker là một `UStaticMeshComponent` chuyên dụng. Constructor của nó quyết định các mặc định an toàn cho **mọi marker của loại này**, dù instance được tạo lúc nào.

### 6.1. PreviewMarkerComponent.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "Components/StaticMeshComponent.h"
#include "PreviewMarkerComponent.generated.h"

UCLASS(ClassGroup=(PreviewBench), meta=(BlueprintSpawnableComponent))
class PREVIEWBENCHLAB_API UPreviewMarkerComponent
    : public UStaticMeshComponent
{
    GENERATED_BODY()

public:
    UPreviewMarkerComponent();
};
```

### 6.2. PreviewMarkerComponent.cpp

```cpp
#include "PreviewMarkerComponent.h"

UPreviewMarkerComponent::UPreviewMarkerComponent()
{
    PrimaryComponentTick.bCanEverTick = false;
    PrimaryComponentTick.bStartWithTickEnabled = false;

    SetMobility(EComponentMobility::Movable);
    SetCollisionEnabled(ECollisionEnabled::NoCollision);
    SetGenerateOverlapEvents(false);
    SetSimulatePhysics(false);
    SetCanEverAffectNavigation(false);

    SetAutoActivate(false);
    SetVisibility(true);
    SetHiddenInGame(false);
}
```

Không có `BeginPlay` hoặc Tick tùy biến trong marker, vì ví dụ không cần hành vi đó. Marker lấy mesh từ Actor **trước khi register**, không tự đi tìm asset hoặc bệ khác.

`BlueprintSpawnableComponent` giúp class có thể được chọn trong các ngữ cảnh Blueprint phù hợp; metadata này không tự tạo Component, không tự lập trình vòng đời và không khiến runtime instance được lưu vào asset.

Không đặt `SetIsVisualizationComponent(true)` cho marker này. Nó là phần xem trước **trong phiên chơi**, không phải visualization chỉ dành cho Editor.

## 7. Viết Actor quản lý hai đường tạo

### 7.1. PreviewBench.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "PreviewBench.generated.h"

class USceneComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UPreviewMarkerComponent;

UCLASS()
class PREVIEWBENCHLAB_API APreviewBench : public AActor
{
    GENERATED_BODY()

public:
    APreviewBench();

    virtual void OnConstruction(const FTransform& Transform) override;

    UFUNCTION(BlueprintCallable, Category="PreviewBench")
    bool SetPreviewPresent(bool bPresent);

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    bool CanAcceptPreviewCommand() const;

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    bool HasPreview() const;

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    int32 GetTrackedPreviewCount() const;

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    int32 GetSuccessfulCreates() const { return SuccessfulCreates; }

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    int32 GetSuccessfulRemoves() const { return SuccessfulRemoves; }

    UFUNCTION(BlueprintPure, Category="PreviewBench")
    bool ReadPreviewWorldLocation(FVector& OutLocation) const;

    UFUNCTION(BlueprintCallable, Category="PreviewBench")
    void PrintSnapshot() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    void ApplyBaseConfiguration();
    bool RemovePreviewInternal();

    UPROPERTY(VisibleAnywhere, Category="PreviewBench")
    TObjectPtr<USceneComponent> SceneRoot;

    UPROPERTY(VisibleAnywhere, Category="PreviewBench")
    TObjectPtr<UStaticMeshComponent> BaseMesh;

    UPROPERTY(VisibleAnywhere, Category="PreviewBench")
    TObjectPtr<USceneComponent> PreviewAnchor;

    UPROPERTY(EditDefaultsOnly, Category="PreviewBench")
    TObjectPtr<UStaticMesh> CubeMesh;

    UPROPERTY(Transient)
    TObjectPtr<UPreviewMarkerComponent> RuntimePreview;

    bool bClosing = false;
    bool bPreviewMutationInProgress = false;
    int32 SuccessfulCreates = 0;
    int32 SuccessfulRemoves = 0;
};
```

Giữ `PreviewBench.generated.h` là include cuối của header. `CubeMesh` chỉnh ở defaults của Blueprint con; field con trỏ Component nền chỉ hiện để đọc ngữ cảnh, không phải lời mời thay root bằng một asset.

### 7.2. PreviewBench.cpp

```cpp
#include "PreviewBench.h"

#include "PreviewMarkerComponent.h"
#include "Components/ActorComponent.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Templates/UnrealTemplate.h"
#include "UObject/UObjectGlobals.h"

namespace
{
    const FName RuntimeMarkerTag(TEXT("PreviewBench.RuntimeMarker"));
}

APreviewBench::APreviewBench()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("SceneRoot"));
    SceneRoot->SetMobility(EComponentMobility::Movable);
    SetRootComponent(SceneRoot);

    BaseMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("BaseMesh"));
    BaseMesh->SetMobility(EComponentMobility::Movable);
    BaseMesh->SetupAttachment(SceneRoot);
    BaseMesh->SetRelativeLocation(FVector(0.0, 0.0, 10.0));
    BaseMesh->SetRelativeScale3D(FVector(2.0, 2.0, 0.2));
    BaseMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    BaseMesh->SetGenerateOverlapEvents(false);
    BaseMesh->SetSimulatePhysics(false);
    BaseMesh->SetCanEverAffectNavigation(false);

    PreviewAnchor = CreateDefaultSubobject<USceneComponent>(
        TEXT("PreviewAnchor"));
    PreviewAnchor->SetMobility(EComponentMobility::Movable);
    PreviewAnchor->SetupAttachment(SceneRoot);
    PreviewAnchor->SetRelativeLocation(FVector(0.0, 0.0, 120.0));
}

void APreviewBench::ApplyBaseConfiguration()
{
    if (IsValid(BaseMesh.Get()))
    {
        BaseMesh->SetStaticMesh(CubeMesh.Get());
    }
}

void APreviewBench::OnConstruction(const FTransform& Transform)
{
    Super::OnConstruction(Transform);
    ApplyBaseConfiguration();
}

void APreviewBench::BeginPlay()
{
    Super::BeginPlay();

    bClosing = false;
    bPreviewMutationInProgress = false;
    SuccessfulCreates = 0;
    SuccessfulRemoves = 0;
    ApplyBaseConfiguration();
}

bool APreviewBench::CanAcceptPreviewCommand() const
{
    const UWorld* World = GetWorld();

    return HasActorBegunPlay()
        && !bClosing
        && !bPreviewMutationInProgress
        && IsValid(World)
        && World->IsGameWorld();
}

bool APreviewBench::HasPreview() const
{
    return IsValid(RuntimePreview.Get())
        && RuntimePreview->GetOwner() == this
        && RuntimePreview->GetAttachParent() == PreviewAnchor.Get()
        && RuntimePreview->IsRegistered();
}

int32 APreviewBench::GetTrackedPreviewCount() const
{
    int32 Count = 0;

    for (UActorComponent* Component : GetInstanceComponents())
    {
        if (IsValid(Component)
            && Component->ComponentTags.Contains(RuntimeMarkerTag))
        {
            ++Count;
        }
    }

    return Count;
}

bool APreviewBench::ReadPreviewWorldLocation(FVector& OutLocation) const
{
    OutLocation = FVector::ZeroVector;

    if (!HasPreview())
    {
        return false;
    }

    OutLocation = RuntimePreview->GetComponentLocation();
    return true;
}

bool APreviewBench::SetPreviewPresent(bool bPresent)
{
    if (!CanAcceptPreviewCommand())
    {
        return false;
    }

    TGuardValue<bool> MutationGuard(bPreviewMutationInProgress, true);

    if (!bPresent)
    {
        return RemovePreviewInternal();
    }

    if (IsValid(RuntimePreview.Get()))
    {
        return HasPreview() && GetTrackedPreviewCount() == 1;
    }

    RuntimePreview = nullptr;

    if (GetTrackedPreviewCount() != 0
        || !IsValid(CubeMesh.Get())
        || !IsValid(PreviewAnchor.Get())
        || !PreviewAnchor->IsRegistered())
    {
        return false;
    }

    UPreviewMarkerComponent* Component =
        NewObject<UPreviewMarkerComponent>(this, NAME_None, RF_Transient);

    if (!IsValid(Component))
    {
        return false;
    }

    Component->ComponentTags.Add(RuntimeMarkerTag);
    Component->SetStaticMesh(CubeMesh.Get());
    Component->SetupAttachment(PreviewAnchor);
    Component->SetRelativeTransform(
        FTransform(
            FRotator::ZeroRotator,
            FVector::ZeroVector,
            FVector(0.25, 0.25, 0.25)));

    RuntimePreview = Component;
    AddInstanceComponent(Component);
    Component->RegisterComponent();

    if (!Component->IsRegistered())
    {
        RuntimePreview = nullptr;
        RemoveInstanceComponent(Component);
        Component->DestroyComponent();
        return false;
    }

    ++SuccessfulCreates;
    return true;
}

bool APreviewBench::RemovePreviewInternal()
{
    UPreviewMarkerComponent* OldComponent = RuntimePreview.Get();

    if (!IsValid(OldComponent))
    {
        RuntimePreview = nullptr;
        return GetTrackedPreviewCount() == 0;
    }

    if (OldComponent->GetOwner() != this)
    {
        return false;
    }

    RuntimePreview = nullptr;
    RemoveInstanceComponent(OldComponent);
    OldComponent->DestroyComponent();
    ++SuccessfulRemoves;
    return true;
}

void APreviewBench::PrintSnapshot() const
{
    FVector PreviewWorld;
    const bool bHasWorldLocation =
        ReadPreviewWorldLocation(PreviewWorld);

    const FString PreviewPath = IsValid(RuntimePreview.Get())
        ? RuntimePreview->GetPathName()
        : TEXT("None");

    UE_LOG(
        LogTemp,
        Display,
        TEXT("PB owner=%s ready=%d has=%d entries=%d creates=%d removes=%d preview=%s hasPos=%d pos=%s"),
        *GetPathName(),
        CanAcceptPreviewCommand() ? 1 : 0,
        HasPreview() ? 1 : 0,
        GetTrackedPreviewCount(),
        SuccessfulCreates,
        SuccessfulRemoves,
        *PreviewPath,
        bHasWorldLocation ? 1 : 0,
        *PreviewWorld.ToString());
}

void APreviewBench::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bClosing = true;
    bPreviewMutationInProgress = true;

    const bool bCleanupAccepted = RemovePreviewInternal();

    UE_LOG(
        LogTemp,
        Display,
        TEXT("PB close owner=%s cleanup=%d entries=%d creates=%d removes=%d"),
        *GetPathName(),
        bCleanupAccepted ? 1 : 0,
        GetTrackedPreviewCount(),
        SuccessfulCreates,
        SuccessfulRemoves);

    Super::EndPlay(EndPlayReason);
}
```

### 7.3. Những chỗ không nên “rút gọn”

- **Không chuyển `CreateDefaultSubobject` vào `SetPreviewPresent`.** Hàm đó chạy trong phiên, không khai báo cấu trúc class.
- **Không dùng `new UPreviewMarkerComponent` hoặc `delete`.** Đây là UObject, không phải object C++ tự quản lý bộ nhớ theo cách ấy.
- **Không bỏ field `RuntimePreview` rồi dựa vào “Component cuối cùng trong mảng”.** Thứ tự tìm được không phải danh tính nghiệp vụ.
- **Không lấy `GetTrackedPreviewCount` làm tổng số mọi Component.** Nó chỉ đếm các instance entry có tag riêng và còn hợp lệ.
- **Không tự gọi `OnComponentCreated` hoặc `BeginPlay`.** Ví dụ đã dùng đường register của engine, không tự ghép thêm lời gọi hook từ bài cũ.
- **Không xóa ba native Component khi tắt preview.** Chúng không phải phần cấp phát tạm của lệnh này.

`TGuardValue` khôi phục giá trị guard khi hàm trả về qua các nhánh khác nhau. Include là `Templates/UnrealTemplate.h`; đối chiếu [API TGuardValue 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/Templates/TGuardValue?application_version=5.5).

### 7.4. Đọc boolean cho đúng

`SetPreviewPresent` trả `true` khi **trạng thái yêu cầu được đáp ứng theo hợp đồng**, không phải luôn luôn có một object mới.

`ReadPreviewWorldLocation` trả thêm boolean vì (0, 0, 0) cũng có thể là một tọa độ hợp lệ trong bài khác. Không lấy giá trị vector mặc định làm bằng chứng “có marker ở gốc”.

`SuccessfulCreates` chỉ tăng sau registration thành công. `SuccessfulRemoves` chỉ tăng khi gỡ một marker còn hợp lệ do Actor sở hữu; dọn phần tạo thất bại không được tính như một marker đã bàn giao thành công.

## 8. Lắp Blueprint con và bộ điều khiển thử

### 8.1. Chuẩn bị hai bệ

1. Tạo Blueprint con từ `APreviewBench`, đặt tên `BP_PreviewBench`.
2. Trong Class Defaults, gán `CubeMesh` là Cube đã xác minh kích thước.
3. Không thêm Component mới; không viết lệnh tạo preview trong Event BeginPlay hoặc Construction Script của Blueprint con.
4. Đặt hai instance A/B theo bảng mục 5.
5. Xác nhận ba Component nền có đúng tên, parent và Transform.
6. Đặt một góc camera nhìn được cả hai bệ; camera chỉ phục vụ quan sát.
7. Lưu map và Blueprint trước khi Play.

Nếu chưa build được class, dừng ở lỗi compiler/UHT đầu tiên có liên quan. Không đổi tên hàng loạt subobject hoặc xóa Blueprint để thử vận may; lưu lỗi và xác nhận đúng module/header trước.

### 8.2. Điều khiển theo từng bước, không dựa vào BeginPlay của Actor khác

Dùng Level Blueprint của map thử để giữ reference tới A và B. Epic hướng dẫn tạo reference từ instance đã chọn tại [Level Blueprint](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6).

Mỗi phím dưới đây dùng **Pressed**, không dùng sự kiện liên tục mỗi frame:

| Phím | Lệnh | Sau lệnh |
|---|---|---|
| 1 | Gọi `PrintSnapshot` A và B | Chỉ đọc baseline |
| 2 | A: `SetPreviewPresent(true)` | In boolean và snapshot cả hai |
| 3 | A: `SetPreviewPresent(true)` | Kiểm yêu cầu lặp |
| 4 | B: `SetPreviewPresent(true)` | Kiểm độc lập |
| 5 | A: `SetPreviewPresent(false)` | Kiểm gỡ |
| 6 | A: `SetPreviewPresent(false)` | Kiểm gỡ lặp |
| 7 | A: `SetPreviewPresent(true)` | Kiểm tạo lại |
| 8 | A: SetActorLocation (0, 300, 0), Sweep false | In snapshot cả hai |
| 9 | A tắt, rồi B tắt | In snapshot cả hai |

Không nối phím 8 vào Tick. Không chạy toàn bộ bảng ngay khi Level Blueprint BeginPlay để rồi giả định A/B đã qua mọi bước khởi tạo. Người học bắt đầu thao tác sau khi phiên chạy, nhấn 1 và chỉ tiếp tục nếu cả hai snapshot có `ready=1`.

Mẫu graph cho một lệnh:

```text
Key 2 Pressed
→ IsValid(Bench_A) và IsValid(Bench_B)?
→ A.SetPreviewPresent(true)
→ PrintString("step=2 accepted=" + giá trị trả về)
→ A.PrintSnapshot()
→ B.PrintSnapshot()
```

Nếu phím không tới Level Script, kiểm focus viewport và các input đã bị consumer ưu tiên cao hơn nhận. Không sửa logic Component để chữa một lỗi input. Luồng và ưu tiên input được mô tả tại [Input Overview](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-overview-in-unreal-engine?application_version=5.6).

## 9. Chạy các lượt độc lập và đối chiếu

### 9.1. PB-R1: tạo, giữ nguyên, gỡ và tạo lại

Khởi đầu phiên mới, cả hai bệ ở Transform gốc. Chạy phím 1 → 9 đúng thứ tự. Dữ liệu dưới đây là kết quả **cần đạt**, chưa phải quan sát.

Trong cột trạng thái, `has/entries/C/R` lần lượt là có marker hợp đồng, instance entry được theo dõi, số tạo thành công và số gỡ thành công.

| Sau phím | A: has/entries/C/R | B: has/entries/C/R | Ý nghĩa |
|---:|---|---|---|
| 1 | 0/0/0/0 | 0/0/0/0 | Chỉ có native structure |
| 2 | 1/1/1/0 | 0/0/0/0 | A tạo đúng một |
| 3 | 1/1/1/0 | 0/0/0/0 | Lệnh bật lặp không cấp phát |
| 4 | 1/1/1/0 | 1/1/1/0 | B có marker riêng |
| 5 | 0/0/1/1 | 1/1/1/0 | A gỡ, B không đổi |
| 6 | 0/0/1/1 | 1/1/1/0 | Lệnh tắt lặp không tăng R |
| 7 | 1/1/2/1 | 1/1/1/0 | A có lần tạo thành công thứ hai |
| 8 | 1/1/2/1 | 1/1/1/0 | Di chuyển không phải tạo mới |
| 9 | 0/0/2/2 | 0/0/1/1 | Cả hai được dọn qua API |

Ở phím 8:

- Tâm marker A cần là (0, 300, 120).
- Tâm marker B vẫn là (400, 0, 120).
- Chân đế A phải đi theo root của A, không làm chân đế B đổi chỗ.
- Chỉ đổi vị trí Actor, không trực tiếp sửa marker bằng công cụ Editor giữa lượt.

Tag và bộ đếm được dùng để đối chiếu đúng fixture. Tên object hoặc địa chỉ con trỏ có thể khác giữa các lần chạy; không đặt điều kiện “marker lần hai phải có đúng hậu tố tên X”.

### 9.2. PB-R2: thiếu mesh là lỗi đầu vào, không phải lỗi Register

Thực hiện ở một phiên riêng:

1. Tạo Blueprint con thử riêng `BP_PreviewBenchMissingMesh`, để `CubeMesh=None`.
2. Đặt một instance vào vùng riêng; không sửa Blueprint gốc A/B.
3. Play và đọc baseline.
4. Gọi bật một lần rồi đọc boolean, số entry và bộ đếm.

Mong đợi: boolean `false`, entry 0, C = 0, R = 0, không có marker hợp lệ. Chân đế không có mesh vì cùng đầu vào rỗng; không được dùng lượt này để nghiệm thu hình học của PB-R1.

Đây là nhánh **bị chặn do thiếu cấu hình**. Đừng gọi `RegisterComponent` nhiều lần để sửa một asset reference chưa được gán.

### 9.3. PB-R3: kết thúc khi marker đang tồn tại

Ở phiên mới có cấu hình đúng:

1. Bật A một lần.
2. In snapshot cho thấy A là 1/1/1/0.
3. Stop PIE mà không gọi tắt trước.
4. Giữ log đóng của đúng World/Actor.

Thiết kế yêu cầu bệ đóng đường nhận lệnh trước khi dọn marker. Log dự kiến của A sau cleanup có entry 0, C = 1, R = 1. Không yêu cầu log của A xuất hiện trước B hoặc trước mọi Actor khác.

`EndPlay` xử lý việc kết thúc phiên/level của Actor; thu hồi bộ nhớ là một giai đoạn khác. Không đo thời điểm GC bằng việc marker vừa biến mất. Xem [Actor Lifecycle UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6).

### 9.4. PB-R4: phiên runtime khác nội dung đã lưu

1. Trước Play, lưu map/Blueprint và ghi ba thành phần nền.
2. Play, bật A và chụp marker cùng snapshot.
3. Stop PIE.
4. Mở lại map, rồi bắt đầu một phiên mới.
5. Đọc lại baseline trước lệnh bật.

Kỳ vọng của bàn thử: native structure vẫn có; phiên mới chưa có runtime marker, C/R bắt đầu 0. Không dùng Keep Simulation Changes hoặc công cụ copy Component ngược sang Editor trong lượt này.

Marker có `RF_Transient`; field giữ ref có `Transient`. Đây là quyết định không lưu dữ liệu tạm của ví dụ, **không phải hệ thống lưu/khôi phục trạng thái**. Nếu game cần ghi “bệ đang xem trước”, lưu dữ liệu ý định có phiên bản và tái tạo hợp lệ khi nạp, không ghi địa chỉ UObject. Xem nghĩa property `Transient` trong [UPROPERTY](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6).

## 10. Vì sao chọn kiến trúc này?

### 10.1. Ba thành phần nền, một phần tùy thời điểm

Root, chân đế và anchor mô tả hình dạng/điểm lắp cơ bản của class. Dùng native default subobject giúp Blueprint con hiểu cấu trúc trước khi chơi. Marker chỉ là đầu ra của lệnh, nên có vòng đời ngắn hơn.

Không nên tạo mọi thứ runtime chỉ vì “C++ linh hoạt hơn”. Ngược lại, cũng không nên đặt sẵn hàng nghìn Component mặc định khi một tập nhỏ chỉ xuất hiện theo nhu cầu mà chưa cân nhắc tải thực tế.

### 10.2. Anchor trung tính thay vì gắn vào mesh đã Scale

Scale (2, 2, 0.2) của chân đế nhằm tạo hình, không phải hợp đồng tỷ lệ cho marker. Anchor có Scale 1, nên kích thước 25 cm của marker không bị nhân theo hình chân đế.

Nếu thiết kế sau này muốn marker cùng co giãn với bệ, phải đổi rõ quan hệ và bảng kỳ vọng; không chèn một phép chia Scale để che việc chọn sai parent.

### 10.3. Setter hội tụ thay vì tạo theo mọi lần gọi

Bật lặp rất dễ xảy ra khi UI refresh, input phát lại hoặc hai nguồn cùng gửi một ý định. Một API “đặt hiện diện” kiểm trạng thái sẽ không tự nhân đôi marker.

Điều này không biến code thành thread-safe. Toàn bộ API trong bài được gọi đồng bộ trên game thread. Với request bất đồng bộ, cần kiểm chủ sở hữu và phiên trước khi đưa dữ liệu về đường gọi này.

### 10.4. Actor giữ trách nhiệm gỡ phần nó tạo

Component không đi tìm và xóa “mọi marker trong level”. Actor có ref chính xác, kiểm owner và chỉ dọn entry của mình.

Nếu thay marker bằng Component có timer, delegate hoặc tác vụ ngoài, bổ sung hợp đồng đóng của class đó trước khi gọi destroy. Không giả định `Deactivate` sẽ xóa mọi subscription tùy biến.

### 10.5. Biên chưa hỗ trợ

- **Người khác hủy hoặc detach marker trực tiếp:** đây là vi phạm hợp đồng bàn thử. API phát hiện invariant không khớp thì trả lỗi, không tự tạo bản sao để che dấu vết.
- **Chuyển World hoặc stream lại cùng một object theo cấu hình đặc biệt:** phải kiểm lại lifecycle/session policy; không lấy phiên fresh-instance làm bằng chứng bao phủ tất cả.
- **Replication:** việc server tạo được Component không có nghĩa client có cùng object hoặc quyền. Ví dụ không triển khai mạng.
- **Dữ liệu custom Component cần trước BeginPlay:** dùng đường cấu hình và đăng ký phù hợp, không chuyển field bắt buộc sang setter chạy quá muộn.
- **Hiệu năng:** registration có chi phí, nhưng bài chưa đo. Không nói dynamic luôn nhanh hơn hoặc pooling luôn cần thiết.

## 11. Lỗi thường gặp và cách sửa

| Biểu hiện hoặc cách làm sai | Nguyên nhân cần kiểm | Hệ quả | Cách sửa và bằng chứng |
|---|---|---|---|
| Con trỏ hợp lệ nhưng không thấy marker | Mới `NewObject`, chưa register | Kết luận nhầm lỗi material/camera | Kiểm `IsRegistered` trước; sửa đường register rồi đọc snapshot và hình |
| Bật hai lần có hai marker | Mỗi request đều `NewObject` | Số Component và chi phí tăng ngoài ý định | Setter hội tụ; PB-R1 phím 2/3 phải giữ C = 1 |
| Marker nằm sai vị trí | Đã chọn Outer nhưng chưa attachment | Hình không theo bệ | Đọc parent cụ thể, relative và world; gắn anchor khi chưa registered |
| Marker méo theo chân đế | Gắn dưới `BaseMesh` Scale không đều | 25 cm không còn đúng theo fixture | Gắn dưới anchor trung tính; tính lại chiều dài theo đúng chuỗi |
| Dùng `CreateDefaultSubobject` từ một nút UI | Nhầm khai báo cấu trúc với request runtime | Lỗi lifecycle/object initializer | Chuyển phần tạm sang đường runtime; native structure chỉ ở constructor |
| Tắt preview làm mất chân đế | Xóa tất cả StaticMeshComponent | Phá cấu trúc mặc định | Dọn đúng field marker; xác nhận ba native ref vẫn đúng |
| A bật làm B đổi trạng thái | Dùng ref chung/static hoặc lấy Actor đầu tiên | Mất tính độc lập instance | Dùng Target rõ ràng; chạy bảng A/B và log owner path |
| Gọi hook lifecycle bằng tay | Ghép công thức cũ với register hiện tại | Khởi tạo/side effect lặp | Đọc API đường tạo; không tự gọi BeginPlay/OnComponentCreated trong ví dụ |
| Có entry nhưng chưa được render | Nhầm `AddInstanceComponent` với register | Kiểm tra bookkeeping thành công nhưng scene chưa đúng | Ghi riêng entry, registered, mesh và visibility |
| Đổi `AutoActivate` khi chơi để bật hình | Nhầm activation với visibility và sai thời điểm cấu hình | Hành vi phụ thuộc loại Component, khó tái hiện | Giữ mặc định trong constructor; kiểm render riêng, không dùng nó làm switch |
| Giữ pointer rồi gọi sau khi gỡ | Không xóa tay cầm trước callback/cleanup | Dùng object không còn hợp đồng hoạt động | Xóa ref do owner quản lý, kiểm hợp lệ; không suy từ raw address |
| Tưởng dọn entry đã hủy Component | Chỉ RemoveInstanceComponent | Object/scene có thể vẫn hoạt động | Gọi đúng destroy cho marker; readback has/entry và hình |
| Tạo lại với tên cũ cố định | Coi tên object tạm là ID ổn định | Dễ xung đột hoặc đọc nhầm log | Cho engine đặt tên; dùng owner, bước thử và bộ đếm riêng |
| Marker còn trong Editor sau thử | Đã copy/giữ thay đổi hoặc dùng đường Editor khác | PB-R4 mất baseline | Không lưu chéo World trong lượt; giữ bản map thử gốc và ghi thao tác đã làm |
| Register báo lỗi nhưng vẫn tăng C | Tăng bộ đếm trước kiểm kết quả | Bảng trông đạt dù đầu ra chưa sẵn sàng | Chỉ tăng sau xác nhận registered; phần thất bại phải dọn riêng |
| Lỗi chỉ khi nhập phím | Input chưa tới đúng graph hoặc graph gọi nhiều lần | Đổ lỗi cho NewObject | In mã bước ở đầu driver, dùng Pressed và xác nhận Target/World |

Khi lỗi không khớp dự đoán, giữ snapshot trước/sau và trạng thái build. Không thay đồng thời tên subobject, mesh, API tạo và attachment rồi gọi kết quả mới là một phép sửa đã khoanh nguyên nhân.

## 12. Bài thực hành

Các bài độc lập. Không dùng trạng thái cuối bài trước làm đầu bài sau.

### Bài 1. Chọn đường tạo theo trách nhiệm

Một kiosk có camera luôn có từ lúc Actor được dựng, một anchor luôn có để đặt tooltip và một mesh highlight chỉ xuất hiện khi người dùng mở phần xem trước.

Với mỗi phần, chọn native default subobject hoặc runtime Component, nêu nơi tạo và một bằng chứng cần kiểm. Giả định camera là phần cấu trúc bắt buộc, không phải camera tạm của một chế độ tùy chọn.

### Bài 2. Đọc một dãy lệnh

Actor mới có C = 0, R = 0, không có marker; mọi đầu vào hợp lệ. Dãy lệnh là:

```text
true, true, false, false, true, false
```

Viết bảng sau từng lệnh gồm has, entry, C, R. Boolean thành công có chứng minh đã tạo object mới không?

### Bài 3. Tính parent và tọa độ

Actor ở (100, 200, 0), không xoay, Scale 1. Anchor ở relative (0, 0, 120). Marker có relative (30, 0, 0), Scale 0.25 từ Cube 100 cm.

1. Tính tâm world và đáy marker.
2. Đổi Actor Location thành (100, 260, 0), giữ mọi thứ khác. Tâm mới là gì?
3. Nếu thay vì anchor, marker được gắn vào mesh có Scale (2, 2, 0.2), vì sao không được dùng ngay công thức cũ? Không cần giả định pivot mới.

### Bài 4. Phân loại bằng chứng

Một log ghi:

```text
NewObject trả ref hợp lệ
GetTrackedPreviewCount = 1
IsRegistered = false
mesh đã được gán
```

Hãy chỉ ra điều đã chứng minh, điều chưa chứng minh và bước sai nếu lập trình viên khẳng định “Component đã render vì nó nằm trong instance array”. Nêu một thao tác sửa chính, không đề xuất đổi camera/material trước.

### Bài 5. Rà soát quy trình gỡ

Một bản sửa làm theo thứ tự: gọi `RemoveInstanceComponent`, bỏ qua `DestroyComponent`, giữ pointer, và cuối cùng đặt C về 0 để giao diện trông như ban đầu.

Chỉ ra ít nhất bốn vấn đề. Viết lại trình tự theo trách nhiệm của Actor sở hữu; không cần chép toàn bộ code.

### Bài 6. Quyết định lưu trạng thái

Game muốn sau nạp lại hiển thị phần xem trước ở kiosk K07. Một đề xuất ghi raw pointer của runtime marker vào file SaveGame rồi nạp lại pointer đó.

Viết quyết định thay thế gồm dữ liệu cần lưu, điều kiện tái tạo và cách xử lý kiosk/asset không còn tồn tại. Tách việc đọc dữ liệu với quyền tạo Component trong World mới.

## 13. Đáp án gợi ý Bài thực hành

<details>
<summary>Đáp án gợi ý cho sáu bài tập</summary>

**Bài 1.** Camera bắt buộc và anchor thuộc cấu trúc, nên khai báo ở constructor bằng default subobject, cấu hình quan hệ rõ ràng. Highlight theo yêu cầu dùng đường runtime với đúng Actor làm Outer, cấu hình, attachment, registration và owner cleanup. Kiểm camera/anchor trên hai instance và kiểm highlight không có trước yêu cầu; việc cùng là Component không khiến vòng đời của chúng giống nhau.

**Bài 2.**

| Lệnh | has | entry | C | R |
|---|---:|---:|---:|---:|
| true | 1 | 1 | 1 | 0 |
| true | 1 | 1 | 1 | 0 |
| false | 0 | 0 | 1 | 1 |
| false | 0 | 0 | 1 | 1 |
| true | 1 | 1 | 2 | 1 |
| false | 0 | 0 | 2 | 2 |

Tất cả có thể trả true vì trạng thái yêu cầu đã đạt. Chỉ hai lần true từ trạng thái không có mới tăng C; gọi lại không phải một lần tạo.

**Bài 3.** Tâm ban đầu là (130, 200, 120); nửa chiều cao 12.5 nên đáy Z = 107.5. Sau dịch Actor, tâm là (130, 260, 120). Nếu parent là mesh Scale không đều, relative offset và kích thước đi qua một Transform khác; phải đọc toàn bộ chuỗi parent/pivot/rotation và quy ước scale thay vì giả định nó là anchor Scale 1.

**Bài 4.** Có UObject instance, một entry bookkeeping và một mesh reference; chưa chứng minh registration hoặc hình render. Bước sửa chính là hoàn tất đăng ký sau khi cấu hình và parent đã đúng, rồi đọc lại `IsRegistered` cùng trạng thái nhìn thấy. Không dùng instance array làm bằng chứng scene.

**Bài 5.** Remove entry không tự là destroy; pointer cũ còn được dùng; C là lịch sử tạo chứ không phải số hiện diện; không kiểm owner; không chặn request trong cleanup. Trình tự phù hợp: chặn thao tác đang đổi trạng thái, lấy đúng ref/kiểm owner, xóa tay cầm trước callback, dọn entry, destroy Component, cập nhật số gỡ sau một lần gỡ thật, readback. Giữ native structure và các Actor đối chứng.

**Bài 6.** Lưu dữ liệu như ID kiosk K07, ý định bật preview và ID/phiên bản cấu hình cần dùng, không lưu địa chỉ object. Sau khi nạp dữ liệu, resolve kiosk/asset trong World hiện tại, kiểm hợp lệ và quyền của phiên, rồi gửi setter qua owner đang sẵn sàng. Nếu kiosk hoặc asset thiếu, ghi trạng thái không thể phục hồi và xử lý theo chính sách game; không spawn tùy ý một đối tượng khác để che thiếu dữ liệu.

</details>

## 14. Câu hỏi tự kiểm tra

1. Vì sao hai Actor cùng class không nên dùng chung một con trỏ Component static, dù chúng có thể tham chiếu cùng mesh asset?
2. `NewObject`, `AddInstanceComponent` và `RegisterComponent` trả lời ba câu hỏi khác nhau như thế nào?
3. Vì sao parent và dữ liệu cần thiết được chuẩn bị trước registration?
4. Khi marker đã registered, vì sao `HasPreview` vẫn kiểm owner và attachment parent?
5. `SetAutoActivate(false)` trong constructor marker có nghĩa là marker chắc chắn không được render không?
6. Tại sao đặt `RuntimePreview=nullptr` trước destroy lại khác với dùng `delete`?
7. Vì sao đọc vector (0, 0, 0) phải đi kèm boolean trong `ReadPreviewWorldLocation`?
8. Sau khi Stop PIE, điều gì chứng minh đã dọn logic/scene, và điều gì vẫn chưa chứng minh về bộ nhớ hoặc phiên sau?

<details>
<summary>Đáp án gợi ý cho tám câu tự kiểm tra</summary>

1. Component là instance có owner và trạng thái riêng; con trỏ static làm các bệ tranh cùng một đối tượng. Asset mesh là dữ liệu nguồn dùng chung, khác với Component instance đặt asset đó vào scene.
2. NewObject tạo object; AddInstanceComponent quản lý danh sách instance của Actor; RegisterComponent đưa Component vào đường hoạt động với World và các trạng thái liên quan. Không bước nào tự thay thế toàn bộ hai bước kia.
3. Hook đăng ký và lifecycle có thể đọc cấu hình. Sửa dữ liệu quan trọng sau đó có thể quá muộn hoặc phát thêm side effect; chuẩn bị trước làm hợp đồng khởi tạo rõ ràng hơn.
4. Registered chỉ nói một phần trạng thái. Một marker bị detach hoặc thuộc sai Actor không đáp ứng hợp đồng PreviewBench, nên API phải phát hiện thay vì nhân đôi để “sửa”.
5. Không. Activation và visibility/render không phải một trục chung cho mọi class. Marker của bài có mesh/visibility riêng và không có hành vi Activate tùy biến.
6. Xóa tay cầm ngăn API tiếp tục dùng marker đang được gỡ; DestroyComponent đi qua lifecycle Component. `delete` bỏ qua hệ thống UObject và không phải cách kết thúc nó.
7. Gốc world có thể là một vị trí thật. Boolean cho biết có dữ liệu theo hợp đồng; vector zero khi false chỉ là đầu ra mặc định đã khởi tạo.
8. Log owner cleanup, entry và trạng thái marker cho bằng chứng của đường đóng; không xác nhận thời điểm GC, không tự xác nhận đã lưu đúng map và không thay cho baseline của một phiên mới.

</details>

## 15. Checklist nghiệm thu

- [ ] Ghi đúng phiên bản engine, module và macro export của bốn file ví dụ.
- [ ] Build/UHT không báo lỗi; nếu chưa build, ghi rõ NOT RUN.
- [ ] Ba native Component nền có đúng danh tính và attachment trên cả A/B.
- [ ] Cube đã được kiểm kích thước/pivot trước khi áp Scale của fixture.
- [ ] Không gọi lệnh preview từ constructor hoặc Construction Script.
- [ ] Chỉ bắt đầu dãy lệnh khi đúng Actor/World có ready bằng 1.
- [ ] PB-R1 chứng minh bật/tắt lặp không làm tăng C/R sai.
- [ ] Instance entry và ref hiện tại khớp; không có marker thứ hai bị che khuất.
- [ ] Di chuyển A cho đúng world position dự đoán, B giữ nguyên.
- [ ] PB-R2 chặn thiếu mesh trước cấp phát, không sửa asset gốc.
- [ ] PB-R3 ghi cleanup khi marker còn tồn tại, không khẳng định thời điểm GC.
- [ ] PB-R4 phân biệt runtime instance với map/Blueprint đã lưu.
- [ ] Không dùng AddInstanceComponent hoặc AutoActivate như lệnh register/save/visibility tổng hợp.
- [ ] Gỡ đúng marker do owner tạo; native root/base/anchor vẫn còn.
- [ ] Bàn giao ảnh, log và bảng expected/observed; mục chưa chạy giữ NOT RUN.

Một phiếu kết quả ban đầu có thể dùng cấu trúc sau. Các giá trị observed để trống có chủ ý vì chưa có phép chạy thực tế:

```json
{
  "fixture": "PreviewBench",
  "engineTarget": "5.6",
  "moduleExample": "PreviewBenchLab",
  "sourceFiles": ["PreviewMarkerComponent.h", "PreviewMarkerComponent.cpp", "PreviewBench.h", "PreviewBench.cpp"],
  "contentPackages": ["/Game/PreviewBench/BP_PreviewBench", "/Game/PreviewBench/L_PreviewBench"],
  "expectedNativeComponentsPerBench": ["SceneRoot", "BaseMesh", "PreviewAnchor"],
  "observedArtifacts": null,
  "executionStatus": "NOT RUN",
  "actors": {
    "A": {"initialLocationCm": [0, 0, 0]},
    "B": {"initialLocationCm": [400, 0, 0]}
  },
  "PB-R1": {
    "expectedFinal": {
      "A": {"has": false, "entries": 0, "creates": 2, "removes": 2},
      "B": {"has": false, "entries": 0, "creates": 1, "removes": 1}
    },
    "observed": null
  },
  "PB-R2": {"expectedCreateAccepted": false, "observed": null},
  "PB-R3": {"expectedAEntriesAfterCleanup": 0, "observed": null},
  "PB-R4": {"expectedFreshPreviewCount": 0, "observed": null},
  "packagedBuild": "NOT RUN"
}
```

Bốn tên file trong phiếu là đầu ra mã nguồn của module ví dụ; package Blueprint/map là đầu ra nội dung cần bàn giao, không phải xác nhận đã được tạo. Nếu module thật khác tên, ghi lại tên thật và macro export tương ứng trước khi build. Dùng các cổng sau để nối hiện vật với kết quả của từng lượt, không cộng bộ đếm từ các phiên độc lập:

| Cổng | Given — đầu vào và mốc | When — thao tác cần kiểm | Then — điều kiện chấp nhận và bằng chứng | Trạng thái ban đầu |
|---|---|---|---|---|
| PB-G0 | Bốn file đúng module, toolchain và dependency đã ghi; chưa có bằng chứng build | Build/UHT dự án thử rồi tạo Blueprint con | Build không lỗi liên quan tới class; Blueprint nhận đúng class và các field nền. Giữ log phiên bản/module; chưa build là NOT RUN, lỗi chặn các lượt phụ thuộc là BLOCKED | NOT RUN |
| PB-G1 | A/B ở đúng Transform mục 5, Cube đã xác minh, phiên mới | Nhấn 1 và đọc đúng Actor/World | Cả hai ready = 1, has/entries/C/R = 0/0/0/0; ba Component nền còn nguyên. Snapshot không đúng thì dừng trước phím 2 | NOT RUN |
| PB-G2 | Baseline PB-G1 đạt, không sửa scene giữa lượt | Chạy PB-R1 phím 2–9, giữ snapshot sau mỗi bước | Bảng mục 9.1 khớp toàn bộ, không chỉ hàng cuối; bước 8 A ở (0, 300, 120), B ở (400, 0, 120). Marker là Cube 25 cm, đúng parent/owner, không có bản thừa; cuối lượt A 0/0/2/2 và B 0/0/1/1 | NOT RUN |
| PB-G3 | Phiên PB-R2 riêng với Blueprint thử thiếu mesh | Gửi một lệnh bật | Trả false trước cấp phát thành công, entries/C/R đều 0; không dùng hình học của ca thiếu mesh để nghiệm thu PB-R1 | NOT RUN |
| PB-G4 | Phiên PB-R3 riêng, A đã bật một lần với 1/1/1/0 | Stop PIE khi marker còn tồn tại | Log đóng đúng A ghi cleanup được chấp nhận, entries = 0, C/R = 1/1; không yêu cầu thứ tự đóng A/B hay suy ra thời điểm GC | NOT RUN |
| PB-G5 | Map/Blueprint gốc đã lưu trước thử, không copy thay đổi runtime sang Editor | Thực hiện PB-R4 và mở phiên mới | Cấu trúc nền giữ nguyên; trước yêu cầu bật mới, không có runtime marker và C/R = 0/0. Ghi riêng kết quả phiên mới, không dùng snapshot cuối phiên cũ thay thế | NOT RUN |
| PB-G6 | Có log, ảnh và bảng expected/observed của từng lượt cần nghiệm thu | Đối chiếu manifest với đúng hiện vật và engine đã dùng | Chỉ công nhận phạm vi đã có bằng chứng; packaged build vẫn NOT RUN nếu chưa chạy. Một ô FAIL phải giữ dữ liệu sai lệch, một điều kiện chưa đáp ứng phải ghi BLOCKED thay vì đổi expected để khớp | NOT RUN |

Nếu ready, parent, owner hoặc số entry khác baseline, giữ snapshot và nguyên nhân dừng rồi bắt đầu lại lượt trên phiên mới sau khi sửa đúng phạm vi. Không đổi mesh, attachment và đường tạo cùng lúc để làm bảng cuối trông đúng. Khi bàn giao, thay trạng thái NOT RUN bằng kết quả thực tế kèm bằng chứng của cổng tương ứng; không đánh dấu PASS dựa trên việc JSON hợp lệ hoặc code đọc có vẻ hợp lý.

Giá trị của cách làm không nằm ở việc gọi được một hàm tạo Component. Nó nằm ở chỗ biết phần nào là cấu trúc mặc định, phần nào là object tạm, ai chịu trách nhiệm đưa nó vào World và ai dọn nó khi điều kiện tồn tại kết thúc.

## Tài liệu tham khảo

- [Objects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6): constructor/default subobject và cách tạo UObject; không sao chép các ví dụ API cũ mà chưa đối chiếu header.
- [Components, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/components-in-unreal-engine?application_version=5.6): registration, attachment và các loại Component.
- [SetupAttachment, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/USceneComponent/SetupAttachment?application_version=5.5): parent mong muốn trước registration.
- [RegisterComponent, API hiện hành](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/UActorComponent/RegisterComponent): hợp đồng đăng ký; trang được đọc ở bản hiện hành nên đối chiếu engine 5.6 của dự án.
- [AActor, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/GameFramework/AActor?application_version=5.5): AddInstanceComponent, RemoveInstanceComponent và GetInstanceComponents; nội dung danh mục API cũng có thể tra qua tìm kiếm chính thức khi trang con không tải được.
- [UActorComponent::BeginPlay, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/BeginPlay?application_version=5.5): điều kiện khi Component được thêm sau khi owner đã chơi.
- [DestroyComponent, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/Components/UActorComponent/DestroyComponent?application_version=5.5): kết thúc Component bằng API engine.
- [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6): tham chiếu có theo dõi và weak reference.
- [Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6): Transient và phạm vi chỉnh defaults.
- [Actor Lifecycle, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-actor-lifecycle?application_version=5.6): đường đóng phiên/level và sự khác biệt với thu hồi bộ nhớ.
- [SetAutoActivate, API 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Components/UActorComponent/SetAutoActivate?application_version=5.5): giới hạn thời điểm cấu hình auto activation.
- [TGuardValue, API 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Core/Templates/TGuardValue?application_version=5.5): guard lưu/khôi phục giá trị và đúng include.
- [Level Blueprint, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/level-blueprint-in-unreal-engine?application_version=5.6): tạo reference tới instance để điều khiển bàn thử.
- [Input Overview, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/input-overview-in-unreal-engine?application_version=5.6): luồng nhận input và nguyên nhân một phím không tới Level Script.
