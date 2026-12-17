# Dùng line trace, shape sweep và overlap query để tìm đối tượng

> **Trọng tâm:** Một đường kiểm tra, một hình được quét dọc đoạn và một vùng kiểm tra tại chỗ trả lời ba câu hỏi khác nhau. Bài này dùng bảo tàng ảo để đọc nhãn trưng bày, khảo sát khoảng trống cho bục và liệt kê nhãn ở gần. **Nguyên tắc cốt lõi:** kết quả hình học chỉ là đầu vào; lựa chọn nhãn hợp lệ, khử trùng lặp và thứ tự hiển thị là chính sách của ứng dụng. Luôn đối chiếu bool theo đúng API cùng raw count và danh sách nhãn, không dùng một cờ duy nhất để thay cả ba lớp dữ liệu.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Chọn line trace cho một đoạn không có bề dày, sweep cho hình có kích thước được tịnh tiến và overlap cho tập thành phần giao một vùng tại một thời điểm.
2. Đọc riêng giá trị bool của API, số phần tử kết quả, thông tin blocking và thông tin bắt đầu chồng lấn; không gom chúng thành một cờ “có đối tượng”.
3. Tách trace channel, object type, thành phần bị bỏ qua và điều kiện nghiệp vụ nhận nhãn.
4. Xử lý nhiều component thuộc một Actor nhưng chỉ đại diện cho một nhãn, sau đó sắp xếp bằng khóa ổn định do ứng dụng quy định.
5. Dựng một cảnh Editor có dữ kiện xác định, chạy từng ca đối chiếu và lưu bằng chứng mà không suy diễn kết quả đo chưa thực hiện.

## 1. Bối cảnh và phạm vi

Đây là bài thuộc Va chạm và truy vấn của module phát triển trò chơi bằng Unreal Engine với Blueprint và C++. Kiến thức hỗ trợ xây dựng màn chơi, giao diện tương tác, kiểm thử và đo chi phí truy vấn trước khi đóng gói. Không triển khai mô phỏng vật lý, Character Movement, hệ thống mạng, chọn vật thể qua màn hình hoàn chỉnh hay thuật toán bố trí nội thất.

**Tình trạng kiểm chứng của tài liệu:** mã và các ca bên dưới là hiện vật học tập để bạn tích hợp trong dự án thử nghiệm. Không có bản build Unreal hoặc phiên Play thực tế được thực hiện khi soạn bài. Mọi kết quả trong cột “kỳ vọng” đều là tiêu chí cần chạy để kiểm chứng, không phải log đã quan sát.

## 2. Ba câu hỏi hình học không hoán đổi cho nhau

| Câu hỏi trong bảo tàng ảo | Truy vấn phù hợp | Đầu vào hình học | Điều kết quả không tự chứng minh |
|---|---|---|---|
| Đoạn từ con trỏ khảo sát đến cuối tia gặp mặt chắn nào trước? | Line trace | Start và End | Một bục có bề rộng đi vừa đoạn đó |
| Một thể tích đại diện khoảng trống cho bục gặp thành phần nào dọc đoạn? | Shape sweep | Shape, vị trí đầu/cuối và hướng cố định | Bục thật đã di chuyển hoặc mọi cách bố trí đều hợp lệ |
| Những nhãn nào đang giao vùng đọc nhãn xung quanh điểm này? | Overlap query | Shape tại một vị trí | Nhãn nào nằm trước trên đường, có thể nhìn thấy hay có mặt tiếp xúc gần nhất |

“Đối tượng” trong câu văn sản phẩm có thể là nhãn hoặc vật trưng bày. “Đối tượng” trong kết quả collision thường cụ thể hơn: một primitive component, có thể kèm thông tin body hoặc item. Muốn hiển thị một mục cho mỗi nhãn, bạn phải ánh xạ thành phần hình học sang định danh nhãn; đếm Actor không thay thế được bước đó.

### 2.1. Line trace: đoạn không có bán kính

Với Start là S và End là E, điểm trên đoạn có dạng P(t) = S + t(E − S), với t từ 0 đến 1. Line trace không khảo sát hình cầu quanh mỗi điểm đó. Một khe vừa đường mảnh chưa chắc vừa hình có kích thước.

Trong bài, UWorld::LineTraceSingleByChannel được dùng để lấy blocking hit đầu tiên theo một trace channel. Giá trị trả về là true khi có blocking hit; không phải là lời xác nhận nhãn nghiệp vụ đã được chọn. Một tấm màn thông tin không phải nhãn vẫn có thể là blocking hit đúng về hình học. [API LineTraceSingleByChannel của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/LineTraceSingleByChannel?application_version=5.5).

Khi không có blocking hit, báo “không có blocking hit của phép kiểm tra này”. Đừng tự điền nhãn cũ, đừng đọc Location như bằng chứng hợp lệ và đừng hiểu kết quả là không có bất kỳ vật thể nào trong thế giới.

### 2.2. Sweep: có thể tích nhưng không phải một lần di chuyển

Sweep tịnh tiến một hình dọc đoạn. Hình cầu bán kính 40 cm khảo sát vùng rộng hơn đường tâm; nó có thể gặp cạnh mà đường tâm không đi qua. Trong ví dụ, dùng hình cầu để tránh nhập nhằng hướng của hình hộp. Một sweep với FQuat cố định không biểu diễn quá trình xoay tùy ý của bục.

UWorld::SweepMultiByChannel có thể ghi initial overlaps khi yêu cầu, các touching hits và blocking hit đầu tiên; không tiếp tục tìm mọi thứ phía sau blocking hit gần nhất. Bool của API này phản ánh việc có blocking hit trong kết quả, không đơn thuần phản ánh mảng có phần tử. Vì vậy mảng chỉ chứa touching hits có thể không rỗng trong khi bool là false. [API SweepMultiByChannel của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/SweepMultiByChannel?application_version=5.5).

Trong dữ liệu hit của sweep, Location nói về vị trí hình quét, còn ImpactPoint nói về vị trí tiếp xúc trên vật được gặp. Hai điểm có thể khác nhau. Không đặt một nhãn giao diện ở tâm hình quét rồi gọi nó là điểm tiếp xúc. Nếu bắt đầu trong blocking overlap, bStartPenetrating là tín hiệu phải ghi nhận; dữ liệu này không được dùng trong bài để tự giải chồng lấn. [Cấu trúc FHitResult của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FHitResult?application_version=5.5).

### 2.3. Overlap: tập thành viên tại chỗ

Overlap đặt hình ở một vị trí, không chạy hình dọc đoạn. UWorld::OverlapMultiByObjectType nhận bộ object types và trả các thành phần giao hình; bool báo có overlap được tìm thấy. Không có bảo đảm “phần tử đầu tiên là gần nhất” để ứng dụng dựa vào. [API OverlapMultiByObjectType của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/OverlapMultiByObjectType?application_version=5.5).

Overlap không cung cấp đường đi đã đi qua, thứ tự gặp trên đoạn hoặc một bộ ImpactPoint/Normal tương đương trace hit. Nếu bạn tính khoảng cách từ tâm vùng đến tâm component để xếp UI, hãy đặt tên đúng là khoảng cách đến tâm component. Nó không phải khoảng cách nhỏ nhất đến bề mặt.

### 2.4. Một bảng bool để đặt cạnh cửa sổ log

| Lớp kết quả | true có nghĩa gì trong bài? | false có thể vẫn đi kèm gì? |
|---|---|---|
| Giá trị trả về của wrapper ReadLine/ReadSweep/ReadNearby | Đầu vào hợp lệ và query đã được thực hiện | Query không được thực hiện, có Error, report đã reset |
| Report.bEngineReturn của line single by channel | Có blocking hit | Không có blocking hit hợp lệ |
| Report.bEngineReturn của sweep multi by channel | Có blocking hit | Mảng touching hits không rỗng hoặc mảng rỗng |
| Report.bEngineReturn của overlap multi by object type | Có overlap theo bộ lọc object type | Không có overlap trong bộ lọc đó |
| Report.LabelIds.Num() > 0 | Có định danh nhãn vượt qua ánh xạ nghiệp vụ | RawCount vẫn có thể lớn hơn 0 do gặp vật không phải nhãn |

Tên bool ngắn như bFound dễ xóa mất các khác biệt trên. Mẫu mã giữ hai lớp: bool của wrapper và bEngineReturn của engine. Quy tắc hiển thị chỉ đọc report sau khi wrapper thành công; nếu thất bại phải xóa hiển thị cũ và hiển thị Error.

## 3. Bộ lọc là một phần của câu hỏi

### 3.1. Trace channel khác object type

Trace channel trả lời “thành phần này phản ứng thế nào với loại phép đọc đang hỏi?”. Object type mô tả loại của component để query theo tập loại đối tượng. Không lấy tên trace channel truyền vào object query chỉ vì nó có cùng số enum trong dự án thử.

Bài dành riêng ba slot trong dự án mới:

| Tên cấu hình | Loại channel | Slot trong mã mẫu | Vai trò |
|---|---|---|---|
| GalleryLabelRead | Trace Channel, mặc định Ignore | ECC_GameTraceChannel1 | Đọc nhãn bằng line |
| GalleryPlacement | Trace Channel, mặc định Ignore | ECC_GameTraceChannel2 | Khảo sát thể tích cho bục bằng sweep |
| GalleryNearbyLabel | Object Channel, mặc định Ignore | ECC_GameTraceChannel3 | Thành phần nhãn cho overlap object query |

Đây là **quy ước của fixture**, không phải ý nghĩa cố định của GameTraceChannel1/2/3 trong mọi dự án. Tạo các channel đúng loại trong Project Settings → Engine → Collision; kiểm tra ánh xạ mà dự án thực tế đã lưu rồi mới đối chiếu mã. Nếu dự án có slot đang dùng, dùng dự án học mới hoặc đổi đồng bộ hằng số và cấu hình, không ghi đè cấu hình đang phục vụ tính năng khác.

### 3.2. Query Only và sự kiện overlap

Các hộp trong fixture dùng Query Only, không mô phỏng vật lý. Chế độ này tham gia các spatial queries; nó không phải bật rigid-body simulation. [Collision Response Reference của Epic](https://dev.epicgames.com/documentation/unreal-engine/collision-response-reference-in-unreal-engine).

SetGenerateOverlapEvents(false) trong fixture là có chủ đích. Bài đang gọi query trực tiếp và đọc mảng kết quả, không chờ delegate BeginOverlap/EndOverlap. Một lần hỏi “cái gì đang ở trong vùng?” khác với chuỗi sự kiện theo dõi “vừa vào/vừa ra”. Đừng bật một loạt sự kiện rồi cho rằng đã sửa đúng bộ lọc của query.

### 3.3. Bỏ qua component có phạm vi khác bỏ qua Actor

Toàn bộ hình hộp của phòng thí nghiệm nằm trong **một Actor**. Nếu gọi AddIgnoredActor(this), bạn giấu cả nhãn trước, màn thông tin và nhãn sau khỏi truy vấn. Trong các ca chẩn đoán, chỉ AddIgnoredComponent với component được nêu rõ.

Việc bỏ qua màn thông tin ở một ca riêng chỉ để cô lập ảnh hưởng của bộ lọc. Luồng sản phẩm mặc định không bỏ qua vật che nhãn. Gặp một blocker không hợp lệ về nghiệp vụ vẫn phải tôn trọng kết quả hình học; không âm thầm chạy query khác để chọn nhãn phía sau.

### 3.4. Bộ lọc collision và bộ lọc nghiệp vụ

Có hai thời điểm lọc:

1. **Trước query:** channel/object types, Ignore list, simple/complex và cờ query giới hạn các thành phần engine cần xét.
2. **Sau query:** ánh xạ component đã gặp thành LabelId hợp lệ; vật không ánh xạ được được ghi là UNKNOWN hoặc non-label, không tự biến thành nhãn.

Với line single, lọc nghiệp vụ sau query không làm phát sinh dữ liệu phía sau blocker. Với sweep multi by channel, cũng không thể lấy mảng rồi cho rằng đã khảo sát mọi thành phần đến End nếu trước đó đã có blocker. Với overlap, lọc nghiệp vụ sau query có thể làm số nhãn từ ba component còn hai nhãn hoặc từ một component còn không nhãn.

## 4. Luồng xử lý và hợp đồng dữ liệu

```mermaid
flowchart TD
    A[Yêu cầu đọc nhãn hoặc khảo sát vùng] --> B[Reset report và Error]
    B --> C{Game thread và world hợp lệ?}
    C -- Không --> D[Trả lỗi, không dùng dữ liệu cũ]
    C -- Có --> E{Fixture và số ca hợp lệ?}
    E -- Không --> D
    E -- Có --> F[Đặt đầu vào hình học và bộ lọc]
    F --> G{Loại câu hỏi}
    G --> H[Line single by channel]
    G --> I[Sweep multi by channel]
    G --> J[Overlap multi by object type]
    H --> K[Ghi bool và dữ liệu hit]
    I --> K
    J --> L[Ghi bool và tập component]
    K --> M[Ánh xạ vai trò và nhãn]
    L --> M
    M --> N[Giữ raw count, khử trùng LabelId]
    N --> O[Sắp xếp bằng chính sách rõ ràng]
    O --> P[Quyết định UI và lưu bằng chứng]
```

Mỗi report là một snapshot giá trị tại lúc query đồng bộ. Nó không giữ con trỏ UObject để giao diện dùng về sau. SourceIndex giữ vị trí trong mảng gốc trước khi sort phục vụ đối chiếu; Rows là mảng trình bày đã có tie-breaker. Serial tăng theo mỗi yêu cầu hợp lệ trong phiên chạy, giúp phân biệt một report mới với màn hình còn giữ report cũ.

Không tuyên bố serial hay thứ tự component tái lập bit-for-bit giữa các phiên PIE, máy hoặc phiên bản engine. Tính xác định cần cho bài là: trong cùng fixture với dữ liệu đầu vào không đổi, có chính sách sắp thứ tự rõ, không chọn ngẫu nhiên theo vị trí phần tử do broadphase trả ra.

## 5. Sản phẩm mẫu: GalleryQueryLab trong Editor

### 5.1. Dữ kiện và giới hạn cảnh

Tạo dự án C++ thử nghiệm, dùng bản Unreal Engine 5.x đang cài. Các API chính được đối chiếu tài liệu Epic 5.5; trang hướng dẫn tổng quát có thể hiển thị phiên bản mới hơn. Khi tích hợp, ghi bản engine thực tế, kiểm tra chữ ký trong header đang cài và build trước khi đánh dấu ca đạt.

Dựng level trống chỉ có một Actor GalleryQueryLab tại Location=(0,0,0), Rotation=(0,0,0), Scale=(1,1,1). Không đặt thêm collision geometry, không nhân đôi Actor. Cảnh này dùng đơn vị chuẩn centimeter; mọi tọa độ bên dưới là centimeter trong world có Actor transform đồng nhất.

Có ba làn riêng theo trục Y, các hộp đều có tâm Z=100:

| Làn | Thành phần | Tâm (X,Y,Z) | Half extent | Vai trò query |
|---|---|---|---|---|
| Line | FrontLabel | (300,0,100) | (10,50,50) | Block GalleryLabelRead, nhãn LABEL_FRONT |
| Line | InfoScreen | (450,0,100) | (10,50,50) | Block GalleryLabelRead, không phải nhãn |
| Line | BackLabel | (600,0,100) | (10,50,50) | Block GalleryLabelRead, nhãn LABEL_BACK |
| Sweep | TouchA | (250,400,100) | (10,30,30) | Overlap GalleryPlacement |
| Sweep | TouchB | (450,400,100) | (10,30,30) | Overlap GalleryPlacement |
| Sweep | StopPanel | (650,400,100) | (10,30,30) | Block GalleryPlacement |
| Sweep | TouchC | (850,400,100) | (10,30,30) | Overlap GalleryPlacement |
| Nearby | NearbyA | (350,800,100) | (10,20,20) | Object GalleryNearbyLabel, nhãn LABEL_A |
| Nearby | NearbyAExtra | (350,840,100) | (10,20,20) | Object GalleryNearbyLabel, cũng nhãn LABEL_A |
| Nearby | NearbyB | (650,800,100) | (10,20,20) | Object GalleryNearbyLabel, nhãn LABEL_B |
| Nearby | NearbyC | (1000,800,100) | (10,20,20) | Object GalleryNearbyLabel, nhãn LABEL_C |
| Nearby | ForeignMarker | (500,800,100) | (10,20,20) | Object WorldDynamic, không phải nhãn |

Half extent là nửa kích thước mỗi chiều, không phải kích thước đầy đủ. NearbyA và NearbyAExtra cố ý cùng nhãn; toàn bộ mười hai component vẫn thuộc một Actor. Vì vậy “raw components = 3”, “Actors = 1” và “unique labels = 2” có thể đồng thời đúng ở ca nearby chuẩn.

Không dùng vị trí nằm đúng biên tiếp xúc làm ca nền. Ví dụ LABEL_A và LABEL_B cách tâm vùng 150 cm trong khi bán kính 250 cm; nhãn C nằm ngoài đủ xa. Các tọa độ tránh việc chỉ sai số tiếp xúc nhỏ đã làm ca đổi từ trong thành ngoài.

### 5.2. Hiện vật mã hoàn chỉnh

Tạo C++ Actor tên GalleryQueryLab bằng Editor để dự án sinh file/module hợp lệ. Thay nội dung hai file lớp bằng mã bên dưới; giữ tên module API macro đúng dự án nếu template của bạn yêu cầu. Lớp ví dụ không xuất qua ranh giới module, vì vậy không cần ghi một macro API giả định. Đặt cả hai file trong cùng game module.

Build.cs của game module cần những dependency này, giữ lại các dependency vốn có của template:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine", "PhysicsCore" }
);
```

Đây là phần bổ sung vào constructor của ModuleRules hiện có, không phải toàn bộ file Build.cs. Không tạo một constructor thứ hai. PhysicsCore cung cấp kiểu hình học query được dùng trong cpp.

### 5.3. GalleryQueryLab.h

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "GalleryQueryLab.generated.h"

class UBoxComponent;
class USceneComponent;
class UPrimitiveComponent;
struct FHitResult;

USTRUCT(BlueprintType)
struct FGalleryQueryRow
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly) FName Role = NAME_None;
    UPROPERTY(BlueprintReadOnly) FName LabelId = NAME_None;
    UPROPERTY(BlueprintReadOnly) FString ComponentKey;
    UPROPERTY(BlueprintReadOnly) int32 SourceIndex = INDEX_NONE;

    // Hit fields are meaningful only when bHasHitData is true.
    UPROPERTY(BlueprintReadOnly) bool bHasHitData = false;
    UPROPERTY(BlueprintReadOnly) bool bBlocking = false;
    UPROPERTY(BlueprintReadOnly) bool bInitialPenetration = false;
    UPROPERTY(BlueprintReadOnly) float Time = 0.f;
    UPROPERTY(BlueprintReadOnly) float DistanceCm = 0.f;
    UPROPERTY(BlueprintReadOnly) FVector ShapeLocation = FVector::ZeroVector;
    UPROPERTY(BlueprintReadOnly) FVector ImpactPoint = FVector::ZeroVector;

    // This is distance to a component center, not distance to its surface.
    UPROPERTY(BlueprintReadOnly) bool bHasCenterDistance = false;
    UPROPERTY(BlueprintReadOnly) float CenterDistanceCm = 0.f;
};

USTRUCT(BlueprintType)
struct FGalleryQueryReport
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly) bool bExecuted = false;
    UPROPERTY(BlueprintReadOnly) bool bEngineReturn = false;
    UPROPERTY(BlueprintReadOnly) FName QueryKind = NAME_None;
    UPROPERTY(BlueprintReadOnly) int32 CaseNo = INDEX_NONE;
    UPROPERTY(BlueprintReadOnly) int32 Serial = 0;
    UPROPERTY(BlueprintReadOnly) int32 RawCount = 0;
    UPROPERTY(BlueprintReadOnly) int32 BlockingCount = 0;
    UPROPERTY(BlueprintReadOnly) TArray<FGalleryQueryRow> Rows;
    UPROPERTY(BlueprintReadOnly) TArray<FName> LabelIds;
    UPROPERTY(BlueprintReadOnly) FString Decision;
};

UCLASS()
class AGalleryQueryLab : public AActor
{
    GENERATED_BODY()

public:
    AGalleryQueryLab();

    UFUNCTION(BlueprintCallable, Category="Gallery Query Lab")
    bool ReadLine(int32 CaseNo, FGalleryQueryReport& Report, FString& Error);

    UFUNCTION(BlueprintCallable, Category="Gallery Query Lab")
    bool ReadSweep(int32 CaseNo, FGalleryQueryReport& Report, FString& Error);

    UFUNCTION(BlueprintCallable, Category="Gallery Query Lab")
    bool ReadNearby(int32 CaseNo, FGalleryQueryReport& Report, FString& Error);

    UFUNCTION(BlueprintCallable, Category="Gallery Query Lab")
    void DrawFixture(float Duration = 10.f) const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> SceneRoot;
    UPROPERTY(VisibleAnywhere) TArray<TObjectPtr<UBoxComponent>> Boxes;

    bool bReady = false;
    int32 NextSerial = 0;

    bool BeginQuery(FName Kind, int32 CaseNo, int32 MaxCase,
        FGalleryQueryReport& Report, FString& Error);

    FGalleryQueryRow MakeBaseRow(
        const UPrimitiveComponent* Component, int32 SourceIndex) const;

    void AddHit(const FHitResult& Hit, int32 SourceIndex,
        FGalleryQueryReport& Report) const;

    void FinishReport(FGalleryQueryReport& Report) const;
};
```

### 5.4. GalleryQueryLab.cpp

```cpp
#include "GalleryQueryLab.h"

#include "Components/BoxComponent.h"
#include "Components/SceneComponent.h"
#include "Engine/World.h"
#include "Engine/EngineTypes.h"
#include "Engine/OverlapResult.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "DrawDebugHelpers.h"

namespace GalleryLab
{
    constexpr ECollisionChannel ReadChannel = ECC_GameTraceChannel1;
    constexpr ECollisionChannel PlacementChannel = ECC_GameTraceChannel2;
    constexpr ECollisionChannel NearbyType = ECC_GameTraceChannel3;

    struct FBoxSpec
    {
        const TCHAR* Key;
        FVector Center;
        FVector Extent;
        ECollisionChannel ObjectType;
        ECollisionResponse ReadResponse;
        ECollisionResponse PlacementResponse;
        const TCHAR* Label;
    };

    // This fixture owns these exact component names and transforms.
    const TArray<FBoxSpec>& Specs()
    {
        static const TArray<FBoxSpec> Data = {
            {TEXT("FrontLabel"), FVector(300,0,100), FVector(10,50,50),
                ECC_WorldStatic, ECR_Block, ECR_Ignore, TEXT("LABEL_FRONT")},
            {TEXT("InfoScreen"), FVector(450,0,100), FVector(10,50,50),
                ECC_WorldStatic, ECR_Block, ECR_Ignore, TEXT("")},
            {TEXT("BackLabel"), FVector(600,0,100), FVector(10,50,50),
                ECC_WorldStatic, ECR_Block, ECR_Ignore, TEXT("LABEL_BACK")},
            {TEXT("TouchA"), FVector(250,400,100), FVector(10,30,30),
                ECC_WorldStatic, ECR_Ignore, ECR_Overlap, TEXT("")},
            {TEXT("TouchB"), FVector(450,400,100), FVector(10,30,30),
                ECC_WorldStatic, ECR_Ignore, ECR_Overlap, TEXT("")},
            {TEXT("StopPanel"), FVector(650,400,100), FVector(10,30,30),
                ECC_WorldStatic, ECR_Ignore, ECR_Block, TEXT("")},
            {TEXT("TouchC"), FVector(850,400,100), FVector(10,30,30),
                ECC_WorldStatic, ECR_Ignore, ECR_Overlap, TEXT("")},
            {TEXT("NearbyA"), FVector(350,800,100), FVector(10,20,20),
                NearbyType, ECR_Ignore, ECR_Ignore, TEXT("LABEL_A")},
            {TEXT("NearbyAExtra"), FVector(350,840,100), FVector(10,20,20),
                NearbyType, ECR_Ignore, ECR_Ignore, TEXT("LABEL_A")},
            {TEXT("NearbyB"), FVector(650,800,100), FVector(10,20,20),
                NearbyType, ECR_Ignore, ECR_Ignore, TEXT("LABEL_B")},
            {TEXT("NearbyC"), FVector(1000,800,100), FVector(10,20,20),
                NearbyType, ECR_Ignore, ECR_Ignore, TEXT("LABEL_C")},
            {TEXT("ForeignMarker"), FVector(500,800,100), FVector(10,20,20),
                ECC_WorldDynamic, ECR_Ignore, ECR_Ignore, TEXT("")}
        };
        return Data;
    }

    bool NameLess(FName A, FName B)
    {
        return A.ToString().Compare(
            B.ToString(), ESearchCase::CaseSensitive) < 0;
    }
}

AGalleryQueryLab::AGalleryQueryLab()
{
    PrimaryActorTick.bCanEverTick = false;
    SetReplicates(false);

    SceneRoot = CreateDefaultSubobject<USceneComponent>(TEXT("LabRoot"));
    SceneRoot->SetMobility(EComponentMobility::Static);
    SetRootComponent(SceneRoot);

    for (const GalleryLab::FBoxSpec& Spec : GalleryLab::Specs())
    {
        UBoxComponent* Box = CreateDefaultSubobject<UBoxComponent>(
            FName(Spec.Key));
        Box->SetupAttachment(SceneRoot);
        Box->SetMobility(EComponentMobility::Static);
        Box->SetRelativeLocation(Spec.Center);
        Box->SetBoxExtent(Spec.Extent, false);
        Box->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
        Box->SetCollisionObjectType(Spec.ObjectType);
        Box->SetCollisionResponseToAllChannels(ECR_Ignore);
        Box->SetCollisionResponseToChannel(
            GalleryLab::ReadChannel, Spec.ReadResponse);
        Box->SetCollisionResponseToChannel(
            GalleryLab::PlacementChannel, Spec.PlacementResponse);
        Box->SetGenerateOverlapEvents(false);
        Box->SetSimulatePhysics(false);
        Boxes.Add(Box);
    }
}

void AGalleryQueryLab::BeginPlay()
{
    Super::BeginPlay();
    NextSerial = 0;
    bReady = true;
}

void AGalleryQueryLab::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    bReady = false;
    Super::EndPlay(EndPlayReason);
}

bool AGalleryQueryLab::BeginQuery(
    FName Kind, int32 CaseNo, int32 MaxCase,
    FGalleryQueryReport& Report, FString& Error)
{
    Report = FGalleryQueryReport{};
    Error.Empty();

    if (!IsInGameThread())
    {
        Error = TEXT("GAME_THREAD_REQUIRED");
        return false;
    }

    UWorld* World = GetWorld();
    if (!bReady || !World || !World->IsGameWorld()
        || World->GetNetMode() != NM_Standalone)
    {
        Error = TEXT("RUN_IN_STANDALONE_PLAY_WORLD");
        return false;
    }

    if (CaseNo < 0 || CaseNo > MaxCase)
    {
        Error = TEXT("CASE_OUT_OF_RANGE");
        return false;
    }

    if (!GetActorTransform().Equals(FTransform::Identity, 0.001f))
    {
        Error = TEXT("FIXTURE_ACTOR_TRANSFORM_CHANGED");
        return false;
    }

    const TArray<GalleryLab::FBoxSpec>& Specs = GalleryLab::Specs();
    if (Boxes.Num() != Specs.Num())
    {
        Error = TEXT("FIXTURE_COMPONENT_COUNT_CHANGED");
        return false;
    }

    for (int32 I = 0; I < Specs.Num(); ++I)
    {
        const UBoxComponent* Box = Boxes[I].Get();
        const GalleryLab::FBoxSpec& Spec = Specs[I];
        if (!IsValid(Box) || !Box->IsRegistered()
            || Box->GetOwner() != this
            || Box->GetWorld() != World
            || Box->GetFName() != FName(Spec.Key)
            || Box->GetAttachParent() != SceneRoot.Get()
            || !Box->GetRelativeLocation().Equals(Spec.Center, 0.001f)
            || !Box->GetRelativeRotation().IsNearlyZero(0.001f)
            || !Box->GetRelativeScale3D().Equals(FVector::OneVector, 0.001f)
            || !Box->GetUnscaledBoxExtent().Equals(Spec.Extent, 0.001f)
            || Box->GetCollisionEnabled() != ECollisionEnabled::QueryOnly
            || Box->GetCollisionObjectType() != Spec.ObjectType
            || Box->GetCollisionResponseToChannel(GalleryLab::ReadChannel)
                != Spec.ReadResponse
            || Box->GetCollisionResponseToChannel(GalleryLab::PlacementChannel)
                != Spec.PlacementResponse
            || Box->GetGenerateOverlapEvents()
            || Box->IsSimulatingPhysics())
        {
            Error = FString::Printf(
                TEXT("FIXTURE_COMPONENT_CHANGED:%d"), I);
            return false;
        }
    }

    if (NextSerial == MAX_int32)
    {
        Error = TEXT("SERIAL_EXHAUSTED_RESTART_PLAY");
        return false;
    }

    Report.QueryKind = Kind;
    Report.CaseNo = CaseNo;
    Report.Serial = ++NextSerial;
    return true;
}

FGalleryQueryRow AGalleryQueryLab::MakeBaseRow(
    const UPrimitiveComponent* Component, int32 SourceIndex) const
{
    FGalleryQueryRow Row;
    Row.SourceIndex = SourceIndex;
    Row.Role = FName(TEXT("UNKNOWN"));
    Row.ComponentKey = Component
        ? Component->GetPathName() : TEXT("<null-component>");

    const TArray<GalleryLab::FBoxSpec>& Specs = GalleryLab::Specs();
    for (int32 I = 0; I < Boxes.Num(); ++I)
    {
        if (Boxes[I].Get() == Component)
        {
            Row.Role = FName(Specs[I].Key);
            Row.LabelId = FName(Specs[I].Label);
            Row.ComponentKey = Specs[I].Key;
            break;
        }
    }
    return Row;
}

void AGalleryQueryLab::AddHit(
    const FHitResult& Hit, int32 SourceIndex,
    FGalleryQueryReport& Report) const
{
    FGalleryQueryRow Row = MakeBaseRow(Hit.GetComponent(), SourceIndex);
    Row.bHasHitData = true;
    Row.bBlocking = Hit.bBlockingHit;
    Row.bInitialPenetration = Hit.bStartPenetrating;
    Row.Time = Hit.Time;
    Row.DistanceCm = Hit.Distance;
    Row.ShapeLocation = Hit.Location;
    Row.ImpactPoint = Hit.ImpactPoint;
    if (Row.bBlocking)
    {
        ++Report.BlockingCount;
    }
    if (!Row.LabelId.IsNone())
    {
        Report.LabelIds.AddUnique(Row.LabelId);
    }
    Report.Rows.Add(MoveTemp(Row));
}

void AGalleryQueryLab::FinishReport(FGalleryQueryReport& Report) const
{
    Report.bExecuted = true;
    Report.RawCount = Report.Rows.Num();

    // Strict comparator: no fuzzy "almost equal" comparison in sorting.
    Report.Rows.Sort([](
        const FGalleryQueryRow& A, const FGalleryQueryRow& B)
    {
        if (A.bHasHitData && B.bHasHitData && A.Time != B.Time)
        {
            return A.Time < B.Time;
        }
        const int32 ByKey = A.ComponentKey.Compare(
            B.ComponentKey, ESearchCase::CaseSensitive);
        if (ByKey != 0)
        {
            return ByKey < 0;
        }
        return A.SourceIndex < B.SourceIndex;
    });
    Report.LabelIds.Sort([](const FName& A, const FName& B)
    {
        return GalleryLab::NameLess(A, B);
    });
}

bool AGalleryQueryLab::ReadLine(
    int32 CaseNo, FGalleryQueryReport& Report, FString& Error)
{
    if (!BeginQuery(FName(TEXT("LINE")), CaseNo, 3, Report, Error))
    {
        return false;
    }

    FCollisionQueryParams Params(
        FName(TEXT("GalleryLine")), false, nullptr);
    Params.bIgnoreBlocks = false;
    Params.bIgnoreTouches = false;

    // Deliberate component-level diagnostics, not product default behavior.
    if (CaseNo == 1 || CaseNo == 2)
    {
        Params.AddIgnoredComponent(Boxes[0].Get()); // FrontLabel
    }
    if (CaseNo == 2)
    {
        Params.AddIgnoredComponent(Boxes[1].Get()); // InfoScreen
    }

    const float Y = (CaseNo == 3) ? -200.f : 0.f;
    const FVector Start(0.f, Y, 100.f);
    const FVector End(1000.f, Y, 100.f);
    FHitResult Hit(ForceInit);

    Report.bEngineReturn = GetWorld()->LineTraceSingleByChannel(
        Hit, Start, End, GalleryLab::ReadChannel, Params,
        FCollisionResponseParams::DefaultResponseParam);

    if (Report.bEngineReturn)
    {
        AddHit(Hit, 0, Report);
        Report.Decision = Report.LabelIds.IsEmpty()
            ? TEXT("BLOCKED_NON_LABEL") : TEXT("LABEL_FOUND");
    }
    else
    {
        Report.Decision = TEXT("NO_BLOCKING_HIT");
    }

    FinishReport(Report);
    return true;
}

bool AGalleryQueryLab::ReadSweep(
    int32 CaseNo, FGalleryQueryReport& Report, FString& Error)
{
    if (!BeginQuery(FName(TEXT("SWEEP")), CaseNo, 3, Report, Error))
    {
        return false;
    }

    FCollisionQueryParams Params(
        FName(TEXT("GallerySweep")), false, nullptr);
    Params.bFindInitialOverlaps = true;
    Params.bIgnoreBlocks = false;
    Params.bIgnoreTouches = false;

    if (CaseNo == 1)
    {
        Params.AddIgnoredComponent(Boxes[5].Get()); // StopPanel
    }

    const float Y = (CaseNo == 3) ? 550.f : 400.f;
    const float StartX = (CaseNo == 2) ? 650.f : 0.f;
    const FVector Start(StartX, Y, 100.f);
    const FVector End(1000.f, Y, 100.f);
    const FCollisionShape Shape = FCollisionShape::MakeSphere(40.f);
    TArray<FHitResult> Hits;

    Report.bEngineReturn = GetWorld()->SweepMultiByChannel(
        Hits, Start, End, FQuat::Identity,
        GalleryLab::PlacementChannel, Shape, Params,
        FCollisionResponseParams::DefaultResponseParam);

    bool bInitialBlocking = false;
    for (int32 I = 0; I < Hits.Num(); ++I)
    {
        AddHit(Hits[I], I, Report);
        bInitialBlocking |=
            Hits[I].bBlockingHit && Hits[I].bStartPenetrating;
    }

    if (bInitialBlocking)
    {
        Report.Decision = TEXT("INITIAL_BLOCKING_OVERLAP");
    }
    else if (Report.BlockingCount > 0)
    {
        Report.Decision = TEXT("PATH_SAMPLE_BLOCKED");
    }
    else
    {
        Report.Decision = Hits.IsEmpty()
            ? TEXT("NO_REPORTED_HIT") : TEXT("TOUCHES_WITHOUT_BLOCK");
    }

    FinishReport(Report);
    return true;
}

bool AGalleryQueryLab::ReadNearby(
    int32 CaseNo, FGalleryQueryReport& Report, FString& Error)
{
    if (!BeginQuery(FName(TEXT("NEARBY")), CaseNo, 2, Report, Error))
    {
        return false;
    }

    FCollisionQueryParams Params(
        FName(TEXT("GalleryNearby")), false, nullptr);
    FCollisionObjectQueryParams Objects;
    Objects.AddObjectTypesToQuery(
        CaseNo == 2 ? ECC_WorldDynamic : GalleryLab::NearbyType);

    const FVector Center = (CaseNo == 1)
        ? FVector(0.f,800.f,100.f) : FVector(500.f,800.f,100.f);
    const float Radius = (CaseNo == 1) ? 100.f : 250.f;
    TArray<FOverlapResult> Overlaps;

    Report.bEngineReturn = GetWorld()->OverlapMultiByObjectType(
        Overlaps, Center, FQuat::Identity, Objects,
        FCollisionShape::MakeSphere(Radius), Params);

    for (int32 I = 0; I < Overlaps.Num(); ++I)
    {
        const UPrimitiveComponent* Component = Overlaps[I].GetComponent();
        FGalleryQueryRow Row = MakeBaseRow(Component, I);

        // Membership is not a trace hit. Leave bHasHitData false.
        if (IsValid(Component))
        {
            Row.bHasCenterDistance = true;
            Row.CenterDistanceCm = FVector::Distance(
                Center, Component->GetComponentLocation());
        }
        if (!Row.LabelId.IsNone())
        {
            Report.LabelIds.AddUnique(Row.LabelId);
        }
        Report.Rows.Add(MoveTemp(Row));
    }

    Report.Decision = Report.LabelIds.IsEmpty()
        ? TEXT("NO_ELIGIBLE_LABELS") : TEXT("NEARBY_LABELS");
    FinishReport(Report);
    return true;
}

void AGalleryQueryLab::DrawFixture(float Duration) const
{
    UWorld* World = GetWorld();
    if (!IsInGameThread() || !World || !FMath::IsFinite(Duration)
        || Duration <= 0.f)
    {
        return;
    }

    for (const TObjectPtr<UBoxComponent>& BoxPtr : Boxes)
    {
        const UBoxComponent* Box = BoxPtr.Get();
        if (!IsValid(Box))
        {
            continue;
        }
        const FVector Center = Box->GetComponentLocation();
        DrawDebugBox(World, Center, Box->GetScaledBoxExtent(),
            Box->GetComponentQuat(), FColor::Cyan, false, Duration,
            0, 1.f);
        DrawDebugString(World, Center + FVector(0.f,0.f,65.f),
            Box->GetName(), nullptr, FColor::White, Duration, false);
    }
}
```

### 5.5. Các quyết định thiết kế

- **Query theo yêu cầu, không Tick:** mỗi lần gọi tạo một snapshot có Serial; vẽ UI không chạy lại query.
- **Reset trước mọi lỗi:** yêu cầu CaseNo=99 sau lần đọc nhãn thành công không được giữ nhãn cũ.
- **Không giữ UObject trong report:** Rows lưu giá trị và định danh phục vụ hiển thị/đối chiếu, không trao con trỏ component cho mã dùng ở frame khác.
- **Một Actor, nhiều nhãn:** ánh xạ bằng đúng component đã đăng ký trong fixture. UNKNOWN vẫn được ghi, nhưng không được cấp LabelId.
- **Guard không tự sửa cảnh:** sai transform/collision thì dừng. Guard không chứng minh level không có Actor ngoài; điều kiện scene kiểm soát vẫn phải được xác nhận.
- **Hai góc nhìn thứ tự:** SourceIndex giữ vị trí raw; Rows sort theo Time rồi ComponentKey; LabelIds sort từ điển. Không dùng epsilon trong comparator để tránh quan hệ so sánh không bắc cầu.
- **Trường không áp dụng phải là N/A:** overlap có bHasHitData=false; chỉ đọc CenterDistanceCm nếu bHasCenterDistance=true. Không coi số mặc định 0 là quan sát.
- **Không tự tác động:** mã không di chuyển bục, mở nhãn hay giải chồng lấn. Nó chỉ cung cấp dữ liệu cho quyết định UI.

### 5.6. Đầu-cuối sản phẩm và điểm bàn giao

**Yêu cầu sản phẩm:** người vận hành bảo tàng ảo cần ba kết quả tách biệt: nhãn đầu tiên trên đoạn đọc, báo cáo khảo sát một thể tích cho bục và danh sách nhãn trong vùng gần. Đầu vào là level một Actor tại identity, bảng mười hai component ở mục 5.1 và ba channel đúng loại/slot. Không thay câu hỏi của người vận hành bằng một truy vấn “tìm tất cả” chung chung.

Đầu ra hoàn chỉnh gồm hai file lớp ở trên, cấu hình collision của dự án học, driver ở mục 6 và bộ record ở mục 8. Đặt tên map của dự án học rồi ghi đúng tên đó vào record; bài không giả định một map đã được tạo sẵn. Thực hiện theo thứ tự sau khi tích hợp:

1. **Chuẩn bị:** kiểm tra engine/version, dependency, channel mapping và level chỉ có một fixture. Build trước; nếu build lỗi thì dừng ở bước chuẩn bị, chưa đánh giá runtime.
2. **Thu nhận:** gọi một ca xác định bằng Kind/CaseNo. Wrapper reset report trước guard; chỉ xử lý Rows như kết quả query nếu wrapper thành công.
3. **Biến đổi:** giữ raw rows để đối chiếu, ánh xạ component sang LabelId, khử trùng LabelId và sort theo chính sách đã công bố. Không sửa raw count thành số nhãn.
4. **Trình bày:** LINE mở nhãn chỉ khi LABEL_FOUND; SWEEP trình bày Decision mà không di chuyển bục; NEARBY trình bày LabelIds. Mọi nhánh lỗi hoặc không có nhãn đều phải xóa phần hiển thị cũ.
5. **Nghiệm thu và bàn giao:** người tích hợp ghi quan sát riêng cho mỗi ca, đối chiếu ma trận mục 7 rồi giao người kiểm tra bộ record, bản engine, map và ánh xạ channel. Người kiểm tra không dùng ảnh debug shape thay cho report query.

| Điểm kiểm tra đầu-cuối | Kỳ vọng để chấp nhận sau khi chạy | Trạng thái hiện tại |
|---|---|---|
| Đọc nhãn L0 rồi L1 | L0 mở LABEL_FRONT; L1 ghi InfoScreen blocking và đóng nhãn cũ thay vì mở nhãn phía sau | NOT RUN |
| Khảo sát S1 | Wrapper thành công, engine bool=false nhưng vẫn có ba touching rows; UI không tuyên bố mảng rỗng | NOT RUN |
| Danh sách N0 rồi N2 | N0 có raw 3/nhãn 2; N2 có raw 1/nhãn 0, không giữ A/B của lần trước | NOT RUN |
| Yêu cầu sai sau lần thành công | ReadLine(99) trả lỗi, report reset và UI không giữ kết quả trước; không ghi là query collision thành công | NOT RUN |

Những lựa chọn trong mục 5.5 có hệ quả kiểm thử cụ thể: **reset trước guard** giúp ca lỗi sau thành công phát hiện dữ liệu cũ; **lưu snapshot giá trị thay vì UObject** giữ lớp hiển thị không phụ thuộc vòng đời component; **giữ bool và raw rows riêng** làm S1 khác S3 và N2 khác N1; **dedup theo LabelId thay vì Actor** giữ đủ hai nhãn trong cùng fixture. Đây là bốn lý do thiết kế, không phải bốn dấu hiệu runtime đã đạt.

**Ngoại lệ và khôi phục:** nếu guard báo fixture thay đổi, giữ lỗi và record chưa đạt, khôi phục đúng biến đã sửa rồi chạy lại ca nền. Với initial blocking overlap ở S2, bàn giao trạng thái INITIAL_BLOCKING_OVERLAP và dữ liệu quan sát, không tự coi khoảng trống hợp lệ. Nếu phiên bản engine cho kết quả phụ khác kỳ vọng, lưu cả kỳ vọng và quan sát để người tích hợp đối chiếu header/cấu hình; không tự sửa số liệu cho khớp. Chỉ đánh dấu một ca đạt sau khi có bằng chứng thực cho chính ca đó.

## 6. Driver Blueprint tối thiểu

Sau khi build, đặt đúng một GalleryQueryLab trong level và tạo reference đến nó trong Level Blueprint. Không tìm Actor lại ở mỗi frame. Tạo hàm RunGalleryCase với Kind kiểu Name và CaseNo kiểu Integer:

1. Xóa UI cũ, chọn đúng ReadLine/ReadSweep/ReadNearby; Kind lạ là lỗi driver.
2. Nếu wrapper trả false, hiển thị Error cùng report reset; không dùng LastReport cũ.
3. Nếu true, ghi Serial, QueryKind, CaseNo, bEngineReturn, RawCount, BlockingCount và Decision.
4. Duyệt Rows, ghi SourceIndex/Role/ComponentKey; chỉ đọc hit fields khi bHasHitData=true.
5. Hiển thị LabelIds đã khử trùng/sort; không chọn Rows[0] làm nhãn gần nhất.

Gọi một ca ở BeginPlay mỗi phiên chạy là đủ để bắt đầu. DrawFixture có thể gọi một lần để vẽ hộp. Debug shape là công cụ nhìn cảnh, không phải bằng chứng query đã thành công.

UI LINE chỉ mở nhãn với LABEL_FOUND; BLOCKED_NON_LABEL và NO_BLOCKING_HIT phải xóa nhãn cũ. UI SWEEP hiển thị trạng thái khảo sát, không tự đặt bục. UI NEARBY dùng danh sách LabelIds, vẫn ghi raw count nếu danh sách rỗng.

Nếu thay bằng node Blueprint dựng sẵn, đọc đúng hợp đồng của node single/multi, by channel/for objects đang dùng. Không mặc định bool giống wrapper này. Bài dùng vector cố định để tách lỗi query khỏi bước chuyển con trỏ/camera thành đoạn world; chỉ tích hợp nguồn đầu vào thực sau khi suite cố định đã chạy.

## 7. Ma trận ca kiểm tra có thể đối chiếu

Các kết quả sau là **kỳ vọng thiết kế, chưa chạy**. Chạy từng ca trong cùng fixture không bị sửa, ghi bản engine và report thực tế. Không sửa kỳ vọng để khớp một log sai mà chưa tìm nguyên nhân.

### 7.1. Line: gặp trước khác với nhãn muốn đọc

| Ca | Đầu vào và ignore list | Kỳ vọng hình học | Kỳ vọng nghiệp vụ |
|---|---|---|---|
| L0: ReadLine(0) | (0,0,100) đến (1000,0,100), không ignore | Engine true, RawCount=1, FrontLabel blocking | LABEL_FOUND, [LABEL_FRONT] |
| L1: ReadLine(1) | Như L0, chỉ ignore FrontLabel component | Engine true, RawCount=1, InfoScreen blocking | BLOCKED_NON_LABEL, không LabelId |
| L2: ReadLine(2) | Như L0, ignore FrontLabel và InfoScreen component | Engine true, RawCount=1, BackLabel blocking | LABEL_FOUND, [LABEL_BACK] |
| L3: ReadLine(3) | Đoạn song song ở Y=-200 | Engine false, RawCount=0 | NO_BLOCKING_HIT, không giữ nhãn cũ |

L0 không chứng minh BackLabel không tồn tại. L1 không chứng minh InfoScreen là nhãn. L2 là ca cô lập bộ lọc; không dùng ignore list của nó làm mặc định sản phẩm. L3 vẫn có Return Value wrapper=true và bExecuted=true vì query hợp lệ đã chạy.

Với các hộp của fixture, mặt trước FrontLabel theo trục X ở khoảng X=290 cm. Đây là giá trị hình học dự kiến để kiểm tra đơn vị và vị trí. Không yêu cầu so sánh float tuyệt đối bằng nhau; dùng sai số nhỏ phù hợp phiên bản/thiết lập và lưu giá trị thực tế. Nếu Location xuất hiện ở X=300 thay vì khoảng mặt hộp, hãy kiểm tra xem UI đang in vị trí component hay dữ liệu hit.

### 7.2. Sweep: số hit và bool không đồng nhất

| Ca | Đầu vào chính | Kỳ vọng cần kiểm chứng | Điều không được suy diễn |
|---|---|---|---|
| S0: ReadSweep(0) | Cầu r=40, X=0→1000, Y=400 | TouchA, TouchB và StopPanel; RawCount=3, có 1 blocker, engine true | TouchC không có trong kết quả không có nghĩa nó không tồn tại |
| S1: ReadSweep(1) | Như S0, ignore riêng StopPanel | TouchA, TouchB, TouchC; RawCount=3, BlockingCount=0, engine false | Engine false không có nghĩa mảng rỗng |
| S2: ReadSweep(2) | Tâm bắt đầu X=650 tại StopPanel, đến X=1000 | Phải nhận diện initial blocking overlap, decision INITIAL_BLOCKING_OVERLAP | Không diễn giải một hướng pháp tuyến thành thuật toán tự giải chồng lấn |
| S3: ReadSweep(3) | Cầu r=40, X=0→1000, Y=550 | Engine false, RawCount=0, NO_REPORTED_HIT | Không khẳng định mọi thể tích khác đều đặt được ở đây |

S0 dự kiến có ba thành phần ở fixture đã mô tả. Khi nghiệm thu, nếu quan sát khác ba, đánh dấu chưa đạt và điều tra cấu hình/phiên bản. Không thay kết quả thực bằng dữ liệu kỳ vọng hoặc nới tiêu chí để ca tự đạt.

Với StopPanel, mặt hộp phía trước khoảng X=640. Hình cầu r=40 dự kiến có tâm gần X=600 khi vừa gặp mặt đó. Nếu report in ShapeLocation và ImpactPoint khác nhau gần 40 cm theo trục X ở ca này, đó có thể là kết quả đúng. Cần đọc hai trường trước khi kết luận điểm va chạm sai.

S2 không cố định toàn bộ số dòng sẽ có khi bắt đầu chồng lấn. Tiêu chí cốt lõi là phát hiện blocker ban đầu, không biến Time=0 thành “không di chuyển nên không có gì”, và không hiển thị một điểm tiếp xúc ban đầu như phép đo bề mặt đã được chứng minh. Nếu backend/phiên bản khác xử lý dữ liệu phụ của initial overlap khác nhau, ghi rõ thay vì bịa giá trị.

### 7.3. Nearby: component, Actor và LabelId là ba thước đếm

| Ca | Hình tại chỗ và bộ object types | Kỳ vọng raw | Kỳ vọng nhãn |
|---|---|---|---|
| N0: ReadNearby(0) | Cầu tâm (500,800,100), r=250, chỉ GalleryNearbyLabel | NearbyA, NearbyAExtra, NearbyB; engine true, raw 3 | [LABEL_A,LABEL_B], đúng 2 nhãn |
| N1: ReadNearby(1) | Cầu tâm (0,800,100), r=100, chỉ GalleryNearbyLabel | Không component, engine false, raw 0 | NO_ELIGIBLE_LABELS, danh sách rỗng |
| N2: ReadNearby(2) | Cầu như N0 nhưng chỉ WorldDynamic | ForeignMarker, engine true, raw 1 | NO_ELIGIBLE_LABELS, đúng 0 nhãn |

Ở N0, khoảng cách đến tâm NearbyA và NearbyB đều 150 cm; NearbyAExtra xa hơn một ít vì lệch 40 cm theo Y. Bài không chọn một nhãn thắng cuộc bằng số đo đó; danh sách được khử trùng LabelId và sort từ điển. Muốn đổi UI thành “gần trước” phải định nghĩa cách gộp nhiều component của một nhãn rồi mới sort.

Ví dụ chính sách khác hợp lệ: mỗi LabelId lấy giá trị nhỏ nhất trong các khoảng cách **đến tâm component**, rồi sort tăng dần theo giá trị đó và cuối cùng theo LabelId khi bằng nhau. Chính sách này là định nghĩa sản phẩm, không phải “khoảng cách chính xác đến hiện vật”. Không tự thêm nó vào native fixture rồi giữ nguyên kỳ vọng về thứ tự mà không sửa tiêu chí.

### 7.4. Ca lỗi không chạy query

Thực hiện từng thay đổi sau trong một bản thử có thể khôi phục, không sửa nhiều biến cùng lúc:

- Gọi ReadLine(99): wrapper=false, Error=CASE_OUT_OF_RANGE, bExecuted=false, Serial=0, Rows/LabelIds rỗng.
- Dịch Actor khỏi gốc rồi gọi một ca hợp lệ: wrapper=false với lỗi fixture transform.
- Sửa half extent của một box: wrapper=false với FIXTURE_COMPONENT_CHANGED và chỉ số thành phần.
- Chạy trước BeginPlay hoặc sau EndPlay từ một đường gọi không thuộc luồng mẫu: yêu cầu không được xem là query thành công.
- Dùng chế độ mạng không phải Standalone: wrapper từ chối; bài không có hợp đồng kết quả phân tán.

Không sửa test bằng cách bỏ guard chỉ để lấy một report. Guard đang giúp bạn phát hiện dữ kiện khác fixture. Muốn thử Actor có transform bất kỳ là một yêu cầu mở rộng cần thiết kế lại cách biến đổi tọa độ, không phải lỗi API collision.

## 8. Bằng chứng và tiêu chí nghiệm thu

Mọi ô kết quả chưa quan sát phải ghi NOT RUN, không ghi 0 hoặc PASS. Dùng một record riêng cho từng ca:

```text
Suite / Map / EngineVersion: <thực tế>
FixtureTransform / ChannelMappingChecked: <thực tế>
Case / Kind / Input / IgnoreList: <thực tế>
WrapperReturn / Error / Executed / Serial: NOT RUN
EngineReturn / RawCount / BlockingCount: NOT RUN
RowsWithRoleAndSourceIndex: NOT RUN
LabelIdsAfterDedupSort: NOT RUN
HitFieldsOrNA / CenterDistanceOrNA: NOT RUN
ExpectedDecision: <theo ma trận>
ObservedDecision / Result: NOT RUN
Evidence: <log hoặc ảnh sau khi chạy>
```

Chấp nhận hiện vật khi:

1. Build thành công trên engine được ghi nhận; dependency/include/generated header đúng.
2. Channel đúng loại/slot; level một fixture tại identity, không có geometry ngoài làm nhiễu.
3. L0–L3 có report riêng, gồm tình huống blocker không phải nhãn.
4. S0 dừng ở blocker; S1 chứng minh false với touches không rỗng; S2 nhận diện initial blocking overlap; S3 tách không hit khỏi lỗi wrapper.
5. N0 cho raw 3/owner Actor 1/nhãn 2; N2 cho engine=true nhưng nhãn=0.
6. Report lỗi reset, UI không giữ dữ liệu cũ hoặc đọc trường không áp dụng.
7. Có sort/tie-breaker, không đồng nhất thứ tự engine với gần nhất.
8. Mỗi ca đạt có bằng chứng thực; thay đổi phục vụ ca lỗi đã khôi phục trước khi chạy lại.

Giữ raw rows giúp phân biệt N1 không có component với N2 có component không phải nhãn. Giữ cả engine bool và count giúp phân biệt S1 với S3. Guard đạt chỉ chứng minh đường từ chối/reset, không chứng minh query đã chạy. Suite này không thay kiểm thử tích hợp, profiling hay bản packaged.

## Lỗi thường gặp và cách sửa

Đọc đủ ba cột: một biểu hiện có thể đến từ nhiều tầng, nên phải kiểm tra nguyên nhân trước khi đổi cấu hình.

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả | Cách sửa cụ thể |
|---|---|---|
| L0 không hit nhưng kết luận không có nhãn | Wrapper có thể chưa chạy hoặc FrontLabel không tham gia đúng channel; UI nhầm lỗi cấu hình thành cảnh rỗng | Đọc wrapper/Error trước; nếu đã chạy, đối chiếu slot GalleryLabelRead, Query Only và response Block của FrontLabel, rồi chạy lại L0 với một thay đổi mỗi lần |
| L1 vẫn mở nhãn trước | Bỏ qua sai component hoặc đang hiển thị report cũ; phép thử không còn chứng minh được tác dụng của ignore | Ghi CaseNo/Serial mới và ComponentKey; chỉ ignore Boxes[0] của fixture trong ca L1, xóa UI cũ trước gọi |
| L1 mở nhãn sau InfoScreen | Mã UI tự gọi query khác sau non-label blocker hoặc InfoScreen không còn Block; kết quả không giữ đúng câu hỏi line single | Giữ BLOCKED_NON_LABEL và đóng nhãn; kiểm tra response của InfoScreen. Chỉ dùng L2 như ca chẩn đoán được ghi rõ, không làm mặc định sản phẩm |
| Mọi hộp biến mất khỏi query | AddIgnoredActor(this) loại cả Actor chứa mười hai component, không chỉ hộp muốn cô lập | Bỏ ignore Actor trong fixture; dùng AddIgnoredComponent cho đúng hộp của ca và đối chiếu lại raw rows ở ca nền |
| S1 bị ghi “không có đối tượng” | Chỉ đọc engine bool=false, bỏ qua các touching hits; mất dữ liệu khảo sát | Giữ wrapper bool, bEngineReturn, RawCount và BlockingCount riêng; S1 phải đối chiếu ba touching rows cùng BlockingCount=0, không đổi chúng thành Block |
| S0 xuất hiện TouchC sau StopPanel | StopPanel không còn chặn GalleryPlacement hoặc query hỏi sai channel; suite không còn cùng dữ kiện | Đối chiếu channel và response Block của StopPanel với bảng fixture, rồi chạy lại S0; không sửa kỳ vọng bằng cách xóa TouchC khỏi report |
| N0 hiện A,A,B hoặc chỉ một mục | Dedup theo raw row tạo nhãn trùng, dedup theo Actor gộp mất nhãn; cardinality nghiệp vụ sai | Giữ raw count=3 để kiểm tra rồi AddUnique theo LabelId; so tập nhãn với A/B, không dùng owner Actor làm khóa nhãn |
| Overlap in contact=(0,0,0) như đo thật | Đọc trường hit mặc định khi bHasHitData=false; UI biến dữ liệu không áp dụng thành điểm tiếp xúc | In N/A cho hit fields; chỉ dùng CenterDistanceCm khi bHasCenterDistance=true và ghi rõ metric là khoảng cách đến tâm component |
| UI đổi thứ tự bất thường | Dùng vị trí raw array hoặc tập để trình bày; thứ tự nhận được bị hiểu sai là gần nhất | Giữ SourceIndex phục vụ đối chiếu, sort bằng khóa đã định; nếu muốn “gần trước”, định nghĩa phép gộp metric cho từng LabelId và tie-breaker rồi kiểm tra riêng |
| Build lỗi kiểu shape/overlap | Thiếu dependency/include hoặc dùng chữ ký từ phiên bản khác; chưa thể chạy suite | Kiểm tra PhysicsCore, CollisionShape.h, Engine/OverlapResult.h và header engine đang cài; build lại trước khi ghi runtime, không thay lỗi build bằng PASS |

Đừng đổi mọi response thành Block để “sửa” một ca: nó phá ý nghĩa touching và bộ lọc. Chẩn đoán theo thứ tự: yêu cầu có chạy → hình học → channel/object types → collision/ignore → raw rows → ánh xạ nhãn/UI. Chỉ đổi một biến mỗi lần.

## 9. Chi phí và giới hạn tích hợp

Không có quy tắc query nào luôn rẻ nhất. Đo với cùng scene/đầu vào, tắt debug drawing và log dày, ghi cả chi phí query lẫn xử lý sau query. Bài không công bố số đo hiệu năng.

Khi raw set lớn, có thể khử trùng bằng tập rồi chuyển thành mảng và sort; tập không bảo đảm thứ tự UI. Khi chuyển sang mesh thật, kiểm tra simple/complex collision; hình ảnh nhìn thấy chưa chắc có collision tương ứng.

Bảng Specs chỉ phục vụ fixture. Màn chơi thật cần đăng ký nhãn và quản lý vòng đời riêng. Query đồng bộ không bảo đảm scene còn nguyên về sau; đặt bục cần điều kiện xác nhận cuối riêng. Bài không triển khai bất đồng bộ, mạng hay di chuyển vật.

Sort theo tên không tạo ra “gần nhất”; sort theo khoảng cách tâm không tạo ra “nhìn thấy được”. Path của UNKNOWN chỉ để chẩn đoán trong phiên, không phải định danh nghiệp vụ bền vững.

## Bài thực hành

Viết lời giải trước khi mở đáp án. Mỗi đề là tình huống riêng, không cộng dồn thay đổi vào fixture nền; có thể giải bằng bảng hoặc pseudocode mà không sửa mã mẫu. Bài 1–3 tập đọc kết quả và danh tính, bài 4–5 bổ sung chính sách/ngoại lệ, bài 6 tổng hợp kế hoạch phân biệt hai câu hỏi hình học.

### Bài 1 — Hai bool

ReadSweep(1) trả wrapper=true, bEngineReturn=false, RawCount=3, BlockingCount=0, các role TouchA/B/C. Viết một câu mô tả đúng, hai kết luận sai phải tránh và giá trị bExecuted.

### Bài 2 — Vật chắn không phải nhãn

Một line single gặp bảng hướng dẫn không LabelId trước, nhãn phía sau. Bảng Block channel đọc nhãn. Chỉ lọc bỏ bảng sau query có lấy được nhãn sau không? Nêu trạng thái UI và một ca chẩn đoán có kiểm soát.

### Bài 3 — Danh tính để khử trùng

Overlap trả A1,A2 cùng ROOM_A, B1 thuộc ROOM_B, X1 không có LabelId. Cả bốn component thuộc một Actor. Tính raw count, owner Actor count, số nhãn hợp lệ và danh sách nhãn sort từ điển.

### Bài 4 — Metric khoảng cách

VASE có hai component cách tâm vùng 120 và 160 cm; MAP có một component cách 120 cm; CLOCK cách 90 cm. Mỗi nhãn lấy khoảng cách tâm nhỏ nhất, sort tăng rồi tie-break bằng LabelId từ điển. Viết danh sách cuối và giải thích vì sao chưa phải thứ tự khoảng cách đến bề mặt.

### Bài 5 — Lỗi sau kết quả thành công

UI vừa hiển thị LABEL_FRONT ở serial 7, yêu cầu tiếp theo dùng CaseNo=99. Viết pseudocode xử lý để không giữ nhãn cũ; nêu report dự kiến và vì sao guard đạt không phải bằng chứng query collision đã chạy.

### Bài 6 — Đường mảnh và thể tích

Trong một gian trưng bày độc lập, line giữa hai hộp không gặp hộp, nhưng sphere sweep cùng đường tâm lại gặp blocker do bán kính. Đội UI muốn gộp cả hai kết quả thành “còn chỗ cho bục”. Lập bảng hai dòng nêu câu hỏi thật sự của từng query, cách hiển thị phù hợp và điều chưa được chứng minh. Ghi tối thiểu ba dữ kiện cần đối chiếu, rồi đề xuất một cặp ca kiểm tra chỉ thay bán kính của sphere; không công bố PASS khi chưa chạy.

<details>
<summary>Đối chiếu bài tập sau khi tự giải</summary>

**Bài 1:** bExecuted=true. “Đã khảo sát, báo ba touching components và không có blocking hit theo cấu hình này.” Không nói “không có đối tượng” hoặc “bục thật chắc chắn đặt/di chuyển được”. Wrapper xác nhận đã thực hiện query hợp lệ, còn bool của SweepMultiByChannel chỉ nói về blocking hit; hai câu trả lời khác nhau nên không mâu thuẫn.

**Bài 2:** Không. Single chưa cung cấp dữ liệu sau blocker; lọc nghiệp vụ không tạo thêm hit. UI giữ blocked-non-label. Có thể tạo ca riêng ignore đúng component bảng để cô lập ảnh hưởng, ghi rõ diagnostic, không dùng làm mặc định sản phẩm.

**Bài 3:** Raw=4; owner Actors=1; nhãn hợp lệ=2; [ROOM_A,ROOM_B]. X1 vẫn được giữ trong raw evidence. Dedup theo Actor cho sai một mục.

**Bài 4:** CLOCK(90), MAP(120), VASE(120). MAP thắng tie-break tên. Metric chỉ xét tâm component, chưa tính hình dạng/khoảng cách tối thiểu tới bề mặt.

**Bài 5:** Pseudocode: ClearLabelUI(); gọi ReadLine(99, Report, Error); nếu wrapper=false thì DisplayError(Error), hiển thị trạng thái chưa query và return; chỉ khi true mới xử lý Decision/LabelIds. Kỳ vọng Error=CASE_OUT_OF_RANGE, bExecuted=false, Serial=0, Rows/LabelIds rỗng. Serial 7 và LABEL_FRONT không được giữ lại vì đó là snapshot của yêu cầu trước; guard chặn trước API nên ca này kiểm tra reset/UI, không thực hiện query collision.

**Bài 6:** Không mâu thuẫn vì sphere có thể tích. Một bảng trả lời phù hợp:

| Query | Câu hỏi và hiển thị | Chưa chứng minh |
|---|---|---|
| Line | Đoạn mảnh có blocking hit không; hiển thị không hit theo bộ lọc đang dùng | Bục có kích thước đi vừa hoặc đặt được |
| Sphere sweep | Hình cầu có gặp blocking component dọc đoạn không; hiển thị khảo sát bị chặn | Bục đã di chuyển, xoay hay tìm được vị trí đặt mới |

Đối chiếu Start/End, radius/hình/hướng, channel/object types, ignore list, simple/complex và scene state. Với cặp ca riêng, giữ nguyên mọi yếu tố trừ radius: chọn một bán kính nhỏ hơn khoảng hở đến collision của hai hộp và một bán kính lớn hơn khoảng hở đó, tránh đúng biên tiếp xúc; ghi radius và kết quả kỳ vọng trước khi chạy. Chỉ so kết quả khi cùng loại query và bộ lọc; line không thay thế ca sphere bán kính nhỏ. Hai ca còn NOT RUN đến khi có quan sát. Cách này cô lập ảnh hưởng kích thước thay vì đổi đồng thời hình và bộ lọc.

</details>

## Câu hỏi tự kiểm tra

1. Line không hit còn sphere sweep có blocker có thể cùng đúng không?
2. Bool=false với touches không rỗng xuất hiện ở API nào trong bài?
3. Vì sao single query gặp non-label blocker không cung cấp nhãn phía sau?
4. Overlap có thứ tự gặp trên đường đi hoặc ImpactPoint như trace không?
5. Ba component/một Actor/hai LabelId khác nhau thế nào?
6. Location và ImpactPoint của sweep có thể khác nhau vì sao?
7. Ignore Actor this gây lỗi gì trong fixture?
8. Object type và trace channel khác nhau thế nào?
9. Làm sao phân biệt không có kết quả với chưa chạy query?
10. Build và bảng kỳ vọng đủ để đánh dấu runtime PASS chưa?

<details>
<summary>Đáp án ngắn</summary>

1. Có. Line chỉ kiểm tra đoạn không bề dày, còn sphere có thể gặp cạnh nằm ngoài đường tâm; hai kết quả không trả lời cùng câu hỏi về kích thước.
2. SweepMultiByChannel. Bool phản ánh có blocking hit, vì vậy chỉ có touching hits vẫn tạo mảng không rỗng với bool=false.
3. Line single chỉ cung cấp blocking hit đầu tiên. Lọc bỏ nhãn nghiệp vụ không hợp lệ sau query không sinh dữ liệu của nhãn phía sau.
4. Không. Overlap hỏi tập thành phần giao vùng tại một vị trí, không có quá trình đi từ Start đến End để suy thứ tự gặp hay điểm tiếp xúc như trace.
5. Component là đơn vị hình học được trả, Actor là chủ sở hữu, LabelId là định danh ứng dụng. Nhiều component cùng một Actor vẫn có thể đại diện nhiều nhãn, nên ba số đếm không thay thế nhau.
6. Location là vị trí hình quét khi gặp vật, ImpactPoint là vị trí tiếp xúc trên vật được gặp; sphere có bán kính khiến hai điểm có thể tách nhau.
7. Nó giấu cả Actor đang chứa mọi hộp. Một ca chỉ muốn bỏ một component sẽ mất cả các component còn lại, vì thế không còn cô lập đúng biến.
8. Object type phân loại component để chọn tập loại được hỏi; trace channel chọn loại phép hỏi mà component có response tương ứng. Enum slot giống số không khiến chúng cùng ý nghĩa.
9. Ghi wrapper bool, Error, bExecuted, Serial, engine bool và count. Wrapper=false cùng report reset là chưa query; wrapper=true và bExecuted=true với raw 0 là query đã chạy nhưng không trả phần tử theo bộ lọc đó.
10. Chưa. Build chỉ xác nhận tích hợp mã ở mức biên dịch, bảng chỉ là kỳ vọng; từng ca runtime cần quan sát và bằng chứng riêng, còn lại phải giữ NOT RUN.

</details>

## Checklist nghiệm thu

- [ ] Ghi engine/version và bằng chứng build; chưa build không đánh dấu suite runtime đạt.
- [ ] Xác nhận level một fixture tại identity và khôi phục thay đổi của ca lỗi trước khi chạy ca nền.
- [ ] Chọn đúng đường/thể tích dọc đoạn/vùng tại chỗ.
- [ ] Phân biệt wrapper bool, engine bool và danh sách nhãn.
- [ ] Giữ raw component count trước dedup LabelId.
- [ ] Tôn trọng non-label blocker và giới hạn dừng của multi by channel.
- [ ] Không gán hit fields giả cho overlap.
- [ ] Ghi nhận initial blocking overlap riêng.
- [ ] Kiểm tra channel mapping, Query Only và ignore đúng component.
- [ ] Có chính sách sort/tie-breaker, không suy gần nhất từ phần tử đầu.
- [ ] Report lỗi reset và UI không giữ nhãn cũ.
- [ ] Mỗi ca đạt có bằng chứng; chưa chạy ghi NOT RUN.

## Tài liệu tham khảo

Các API line/sweep/overlap và FHitResult đã được dẫn tại phần giải thích. Các liên kết API ghim 5.5 dùng để đối chiếu hợp đồng, không cam kết dự án đã build trên 5.5; trang không ghim có thể mở phiên bản mới hơn. Luôn chọn đúng engine đang cài và kiểm tra header tương ứng trước khi tích hợp.

- [UWorld::LineTraceSingleByChannel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/LineTraceSingleByChannel?application_version=5.5): tra blocking hit đầu tiên và ý nghĩa bool của line single.
- [UWorld::SweepMultiByChannel, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/SweepMultiByChannel?application_version=5.5): tra initial overlaps, touching hits, giới hạn ở blocker đầu tiên và bool không đồng nghĩa mảng không rỗng.
- [UWorld::OverlapMultiByObjectType, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/OverlapMultiByObjectType?application_version=5.5): tra tập component giao hình tại chỗ và bộ lọc object types.
- [FCollisionQueryParams](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/FCollisionQueryParams): cờ query và ignore lists.
- [FCollisionShape::MakeSphere, UE 5.5](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/PhysicsCore/FCollisionShape/MakeSphere?application_version=5.5): shape/bán kính.
- [FOverlapResult::GetActor, UE 5.5](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FOverlapResult/GetActor?application_version=5.5): chủ sở hữu component và header Engine/OverlapResult.h.
- [Collision Response Reference](https://dev.epicgames.com/documentation/unreal-engine/collision-response-reference-in-unreal-engine): Query Only và cấu hình response.

**Kết luận:** Line trả lời câu hỏi trên đoạn mảnh, sweep khảo sát hình có kích thước dọc đoạn, overlap hỏi membership tại chỗ. Ứng dụng vẫn phải ánh xạ component thành nhãn, giữ ý nghĩa bool đúng API, khử trùng và quyết định thứ tự hiển thị. Mã chưa chạy không phải bằng chứng runtime.
