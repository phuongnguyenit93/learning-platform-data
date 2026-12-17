# Đọc kết quả truy vấn và loại bỏ đối tượng không phù hợp

> **Trọng tâm:** Một phần tử trong mảng kết quả chỉ nói rằng bộ truy vấn đã tìm thấy một hình va chạm thỏa điều kiện hình học và bộ lọc vật lý. Nó chưa phải là đối tượng mà tính năng của bạn được phép chọn. Bài này xây dựng bộ chọn nhãn trong bảo tàng ảo: đọc kết quả thô, xác nhận Actor và Component, lọc theo trạng thái nghiệp vụ, loại trùng, rồi xếp hạng bằng một quy tắc tường minh.
> **Nguyên tắc cốt lõi:** Chỉ chọn sau khi kiểm tra đủ hợp đồng của tính năng; mọi lần không có lựa chọn hoặc xác nhận không còn khớp đều phải xóa nội dung đọc cũ.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt kết quả truy vấn thô, hàng bị loại, ứng viên duy nhất và lựa chọn cuối cùng.
2. Đọc đúng các tham chiếu Actor/Component của kết quả, không dùng việc ép kiểu thành công hoặc `bBlockingHit` thay cho toàn bộ điều kiện chấp nhận.
3. Xây dựng chuỗi kiểm tra có thứ tự, mỗi hàng bị loại có một lý do chính để chẩn đoán.
4. Khử trùng theo Actor, phát hiện ID mơ hồ và chọn nhãn không phụ thuộc thứ tự mảng mà vật lý trả về.
5. Xử lý kết quả rỗng, nhãn hết hiệu lực và thay đổi lựa chọn mà không để giao diện giữ dữ liệu cũ.

## 1. Bối cảnh: chọn nhãn, không chọn mọi thứ gần người xem

Trong một phòng bảo tàng ảo, người xem bấm **Làm mới danh sách**. Hệ thống tìm các Component nằm trong một vùng hình cầu và chọn một nhãn có thể đọc. Một bình trang trí, chân đế, mesh phụ của nhãn hoặc nhãn đang đóng không được trở thành lựa chọn chỉ vì chúng xuất hiện trong truy vấn.

Bài mẫu dùng một điểm khảo sát đặt sẵn, không phụ thuộc hướng camera. Người học có thể di chuyển điểm này trong một cảnh thử nhỏ. Đây là bộ chọn **nhãn gần điểm khảo sát**, không phải hệ thống ngắm, điều khiển di chuyển, kiểm tra đường nhìn hay cơ chế tương tác qua mạng.

Có hai câu hỏi khác nhau:

- **Bộ vật lý trả về gì?** Những Component phù hợp với loại đối tượng và hình truy vấn.
- **Tính năng nhãn chấp nhận gì?** Đúng lớp Actor, đúng Component đại diện, trạng thái đọc hợp lệ, ID hợp lệ và tâm Component trong giới hạn.

Không nên hợp nhất chúng thành `if (Hits.Num() > 0) Read(Hits[0]);`. Mã đó vừa tin thứ tự đầu vào, vừa bỏ qua sự khác nhau giữa một đồ trang trí và một nhãn.

### 1.1. Hợp đồng của sản phẩm nhỏ

| Quyết định | Quy tắc dùng xuyên suốt bài |
|---|---|
| Đơn vị được chọn | Một Actor `AMuseumQueryLabel` |
| Component hợp lệ | Chính `QueryShape` của Actor đó, không phải mọi Component cùng chủ sở hữu |
| Loại truy vấn | Sphere overlap theo Object Type `WorldDynamic` |
| Điều kiện khoảng cách | Khoảng cách 3D từ tâm khảo sát đến tâm `QueryShape` không lớn hơn bán kính |
| Trạng thái đọc | Được bật, Actor không hidden trong game, nội dung không rỗng, shape còn đăng ký và cho phép query |
| ID | Chuỗi ASCII dài 1–32 ký tự; bắt đầu bằng chữ thường hoặc số, các ký tự sau được thêm dấu gạch ngang |
| Loại trùng thông thường | Nhiều hàng cùng Actor hợp lệ chỉ tạo một ứng viên |
| ID trùng giữa các Actor | Loại toàn bộ nhóm Actor mang cùng ID trong tập ứng viên hiện tại |
| Xếp hạng | Ô khoảng cách 1 cm tăng dần, sau đó ID tăng dần theo so sánh phân biệt hoa thường |
| Không có ứng viên | Xóa lựa chọn cũ, trả trạng thái giải thích được, không đọc nhãn dự phòng ngầm |
| Lúc xác nhận đọc | Truy vấn lại; chỉ đọc nếu lựa chọn vẫn là cùng Actor và cùng ID |

ID ở đây là khóa nội dung do người làm cảnh đặt, không phải tên hiển thị trong World Outliner. Nó cũng không phải một quyền truy cập hoặc tham chiếu bền vững đến Actor.

### 1.2. Lựa chọn API

Bài dùng `UWorld::OverlapMultiByObjectType` để thu thập Component trong một sphere. Kết quả là `FOverlapResult`, không phải `FHitResult`. Đây là truy vấn lân cận, **không kiểm tra đường nhìn**; vách ngăn không tự làm nhãn bị loại. Tham khảo [API của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/OverlapMultiByObjectType?application_version=5.5).

## 2. Đọc kết quả theo đúng loại truy vấn

### 2.1. Các tầng dữ liệu

| Tầng | Ý nghĩa | Ví dụ |
|---|---|---|
| Raw row | Một hàng do API trả về | Component chân đế của một nhãn |
| Hàng qua kiểm tra | Actor và Component thỏa các điều kiện của tính năng | Đúng `QueryShape`, nhãn bật đọc |
| Ứng viên Actor duy nhất | Đã bỏ các hàng lặp của cùng Actor | Nhãn `art-a` chỉ xuất hiện một lần |
| Accepted candidate | Không có ID mơ hồ, có khóa xếp hạng hợp lệ | `art-a` được đưa vào danh sách đã sắp xếp |
| Selected | Phần tử đầu danh sách đã sắp xếp | Nhãn hiện trên ô xem trước |

Một Actor xuất hiện trong raw rows không đồng nghĩa nó thuộc accepted candidates. Số Component trả về cũng không phải số Actor có thể đọc.

Trong bài, `UniqueProvisional` là số ứng viên Actor duy nhất **trước** khi kiểm tra ID trùng giữa các Actor. Tên này giúp tránh gọi nhầm một ứng viên tạm là một nhãn đã được chấp nhận.

### 2.2. `FOverlapResult` và `FHitResult` không thay thế nhau

Với overlap, dùng `GetActor()` và `GetComponent()` để lấy đối tượng mà kết quả đang tham chiếu. Đọc xong vẫn phải kiểm tra chúng còn hợp lệ. Không giả định một overlap có một điểm chạm hoặc thứ tự gần–xa như một đường quét. [API GetActor của FOverlapResult](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FOverlapResult/GetActor?application_version=5.5) mô tả quan hệ với Actor sở hữu Component.

Với trace/sweep, `FHitResult` có thêm các trường sau. Không trường nào tự biểu thị quyền đọc nhãn:

| Trường | Ý nghĩa cần nhớ |
|---|---|
| `bBlockingHit` | Tính chất blocking của kết quả |
| `bStartPenetrating` | Truy vấn bắt đầu trong xuyên lấn |
| `ImpactPoint` | Điểm tiếp xúc trên bề mặt |
| `Location` | Vị trí hình truy vấn; với sweep có thể khác điểm tiếp xúc |
| `TraceEnd` | Điểm cuối được yêu cầu, không phải điểm chạm thật |
| `Distance` | Khoảng cách dọc truy vấn, không phải khoảng cách tâm nhãn theo bài |

`GetActor()` và `GetComponent()` vẫn cần được xác nhận và lọc. Bài overlap không tạo giá trị giả cho các trường hit. Đối chiếu [FHitResult của Epic](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FHitResult?application_version=5.5) khi tích hợp trace/sweep.

### 2.3. Hai Boolean khác nhau

`bEngineReportedOverlap` lưu Boolean của đúng API overlap đang gọi; `RefreshLabels()` báo có accepted candidate. Raw có thể chỉ gồm đồ trang trí nên hai giá trị không đồng nghĩa. Không suy rộng Boolean của hàm này sang mọi API có chữ “Multi”; phải đọc hợp đồng từng hàm.

### 2.4. Hậu lọc không sửa được dữ liệu chưa từng được trả về

Một multi line trace **by channel** bị giới hạn bởi blocking hit đầu tiên theo hợp đồng của nó. Nếu hàng đó là đồ trang trí không phù hợp với tính năng, loại hàng này khỏi mảng không làm những đối tượng phía sau tự xuất hiện. Không thể kết luận “đã bỏ đồ trang trí, vậy đã xét tất cả nhãn”. Xem [hướng dẫn Multi Line Trace by Channel của Epic](https://dev.epicgames.com/documentation/unreal-engine/using-a-multi-line-trace-raycast-by-channel-in-unreal-engine).

Chính sách của bài mẫu là:

- Với **overlap gần điểm khảo sát**, đồ trang trí được thu vào raw rows nếu phù hợp Object Type, rồi bị loại khỏi tập nhãn. Nó không đóng vai trò vật che khuất.
- Nếu một tính năng **đường nhìn** có vật che chắn, mặc định coi vật chắn theo cấu hình là vật chắn. Không tự thêm nó vào ignore list rồi query tiếp chỉ vì nó không phải nhãn.
- Muốn thay đổi điều kiện che khuất phải sửa hợp đồng tính năng và kiểm thử, không giấu thay đổi đó trong một hàm lọc.

## 3. Chuỗi xử lý: một lối vào, một nơi quyết định chọn

`IsValid` chỉ kiểm tra hiệu lực của tham chiếu UObject theo cơ chế Unreal tại thời điểm kiểm tra. Nó không kiểm tra class, trạng thái nội dung hay ý nghĩa của Component. Nó cũng không biến một con trỏ tùy ý đã hỏng thành an toàn. Chỉ dùng các tham chiếu do hệ thống Unreal cung cấp; không giữ raw pointer của kết quả để dùng sau một khoảng chờ.

Bộ chọn lưu lựa chọn bằng weak pointer. Weak pointer không giữ Actor sống chỉ để duy trì ô xem trước. Trước khi đọc thật, bộ chọn truy vấn lại và kiểm tra lại. Đây là cách dùng tham chiếu không sở hữu theo [hướng dẫn Object Pointers của Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine).

```mermaid
flowchart TD
    A["Bấm làm mới"] --> B["Xóa report và lựa chọn cũ"]
    B --> C{"World và yêu cầu hợp lệ?"}
    C -- Không --> D["BadContext hoặc BadRequest"]
    C -- Có --> E["Sphere overlap theo Object Type"]
    E --> F{"Còn raw row?"}
    F -- Có --> G{"Actor và Component còn hợp lệ, đúng World?"}
    G -- Không --> H["Ghi một lý do loại hàng"]
    G -- Có --> I{"Đúng lớp và đúng QueryShape?"}
    I -- Không --> H
    I -- Có --> J{"Được đọc, ID đúng, tâm trong vùng?"}
    J -- Không --> H
    J -- Có --> K{"Actor đã có trong tập tạm?"}
    K -- Có --> L["Tăng RepeatedRows"]
    K -- Không --> M["Thêm ứng viên Actor duy nhất"]
    H --> F
    L --> F
    M --> F
    F -- Không --> N["Loại các nhóm ID mơ hồ"]
    N --> O["Sắp theo ô khoảng cách rồi ID"]
    O --> P{"Còn accepted candidate?"}
    P -- Không --> Q["NoRaw hoặc NoAccepted, không chọn"]
    P -- Có --> R["Lưu lựa chọn bằng weak pointer"]
```

### 3.1. Thứ tự kiểm tra

Một raw row chỉ thuộc một nhóm: bị loại bởi guard đầu tiên không đạt, lặp Actor đã hợp lệ, hoặc tạo ứng viên tạm. Khử trùng sau các guard để mesh phụ không chiếm chỗ shape chuẩn. Lý do đầu tiên không phải danh sách mọi lỗi: nhãn vừa đóng vừa sai ID chỉ được tính `NotReadable`; kiểm kê toàn bộ lỗi cần công cụ authoring riêng.

### 3.2. Không dùng “gần bằng nhau” trong comparator

Bài gom khoảng cách vào ô rộng 1 cm:

```text
DistanceBucketCm = floor(DistanceCm)

khóa xếp hạng = (DistanceBucketCm tăng dần, LabelId tăng dần)
```

Nhãn cách 80,2 cm và nhãn cách 80,7 cm cùng thuộc ô 80. Trong ô này, ID quyết định. Đây là đánh đổi có chủ ý: thứ tự ổn định trong cùng một ô được ưu tiên hơn việc luôn chọn điểm gần hơn từng phần nhỏ của centimet.

Không viết comparator dạng “nếu hai khoảng cách gần bằng thì so ID, còn lại so khoảng cách”. Quan hệ “gần bằng” có thể không bắc cầu và làm thứ tự sắp xếp không nhất quán. Hai khóa số nguyên và chuỗi ID duy nhất tạo quy tắc rõ ràng hơn.

“Deterministic” ở đây nghĩa là **cùng tập ứng viên, cùng ô khoảng cách và cùng ID thì có cùng kết quả**, bất kể hoán vị raw rows. Nó không cam kết mô phỏng vật lý, thành viên của truy vấn hay số thực giống hệt giữa mọi nền tảng, mọi frame và mọi máy.

## 4. Sản phẩm mẫu: bộ chọn nhãn bảo tàng bằng C++

Mã dưới đây dành cho một game module C++ Unreal Engine 5, chạy đồng bộ trên game thread. Đây là mã nguồn bài thực hành để bạn đưa vào dự án thử; chưa có kết quả biên dịch hoặc chạy Unreal được xác nhận trong bài.

### Phân tích thiết kế của sản phẩm đầu-cuối

**Đầu vào và đầu ra:** tình huống ở mục 1 dùng bán kính 250 cm, hai nhãn có thể đọc cùng đồ trang trí, mesh phụ và nhãn không phù hợp. Bốn tệp dưới đây tạo nhãn, bộ lọc và report; mục 5 cung cấp vị trí cùng luồng UI; mục 6 lần theo dữ liệu đến `SelectedId`, `OutReason` và `OutText`. Đây là một sản phẩm mẫu thống nhất, không phải bốn snippet độc lập.

| Quyết định | Vì sao chọn | Dấu hiệu kiểm chứng trong sản phẩm |
|---|---|---|
| Kiểm tra đúng Component trước khi khử trùng Actor | Một mesh phụ không được chiếm chỗ của shape chuẩn chỉ vì xuất hiện trước | Fixture bảy hàng ở mục 6 vẫn nhận A sau khi loại mesh phụ A |
| Loại toàn bộ nhóm Actor có ID mơ hồ | Chọn một Actor theo thứ tự gặp sẽ che lỗi dữ liệu và làm lựa chọn khó giải thích | Ngoại lệ A/E ở mục 6.2 loại cả hai, chỉ giữ B nếu B còn hợp lệ |
| Dùng khóa ô centimet rồi ID duy nhất | Có thứ tự tường minh, không dùng quan hệ gần-bằng thiếu tính bắc cầu | A thắng B trong cùng ô 80 dù A xa hơn 0,5 cm; không tuyên bố gần nhất tuyệt đối |
| Truy vấn lại trước lúc đọc và so cùng Actor, Component, ID | Preview có thể hết hiệu lực; người xem chưa xác nhận một nhãn mới | Ca T12 trả `SelectionChanged`, giữ preview mới nhưng để `OutText` rỗng |

**Nhánh ngoại lệ đầu-cuối:** khi tập chỉ còn các ID mơ hồ hoặc nhãn không đọc được, refresh trả `NoAccepted`, xóa `SelectedId` và đặt bucket bằng -1. UI phải xóa nội dung; không dùng phần tử cũ hoặc tự chọn một nhãn trong nhóm lỗi để tạo cảm giác luôn có kết quả. Các ca T08, T10–T14 và T18 ở mục 7 là tiêu chí nghiệm thu dự kiến, chưa phải kết quả chạy Unreal.

### 4.1. Cấu trúc tệp và phụ thuộc

```text
Source/<TenGameModule>/
    MuseumQueryLabel.h
    MuseumQueryLabel.cpp
    MuseumQueryPicker.h
    MuseumQueryPicker.cpp
```

Trong `<TenGameModule>.Build.cs`, giữ nguyên các phụ thuộc đang có và bảo đảm có `Core`, `CoreUObject`, `Engine`. Ví dụ cho một module tối thiểu:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" }
);
```

Nếu module đã khai báo danh sách này, bổ sung tên còn thiếu thay vì dán thêm nhiều khối trùng lặp. Các lớp mẫu được dùng trong **cùng một game module** nên đoạn mã không giả định một tên export macro cụ thể. Nếu chuyển chúng sang module khác, bổ sung macro `TENMODULE_API` thích hợp cho dự án.

Không đổi tên tệp header mà quên đổi dòng `.generated.h`. Dòng generated include phải là include cuối trong mỗi header có reflection.

### 4.2. `MuseumQueryLabel.h`

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MuseumQueryLabel.generated.h"

class USphereComponent;
class UTextRenderComponent;

UCLASS()
class AMuseumQueryLabel : public AActor
{
    GENERATED_BODY()

public:
    AMuseumQueryLabel();

    virtual void OnConstruction(const FTransform& Transform) override;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum")
    FString LabelId = TEXT("label-01");

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum")
    bool bReadable = true;

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum")
    FText Caption;

    UFUNCTION(BlueprintPure, Category = "Museum")
    bool IsReadableNow() const;

    USphereComponent* GetQueryShape() const;

    FText GetCaption() const;

private:
    UPROPERTY(VisibleAnywhere, Category = "Museum")
    TObjectPtr<USphereComponent> QueryShape;

    UPROPERTY(VisibleAnywhere, Category = "Museum")
    TObjectPtr<UTextRenderComponent> LabelText;
};
```

### 4.3. `MuseumQueryLabel.cpp`

```cpp
#include "MuseumQueryLabel.h"

#include "Components/SphereComponent.h"
#include "Components/TextRenderComponent.h"

AMuseumQueryLabel::AMuseumQueryLabel()
{
    PrimaryActorTick.bCanEverTick = false;

    QueryShape = CreateDefaultSubobject<USphereComponent>(
        TEXT("QueryShape"));
    SetRootComponent(QueryShape);
    QueryShape->InitSphereRadius(12.0f);
    QueryShape->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
    QueryShape->SetCollisionObjectType(ECC_WorldDynamic);
    QueryShape->SetCollisionResponseToAllChannels(ECR_Ignore);
    QueryShape->SetGenerateOverlapEvents(false);

    LabelText = CreateDefaultSubobject<UTextRenderComponent>(
        TEXT("LabelText"));
    LabelText->SetupAttachment(QueryShape);
    LabelText->SetRelativeLocation(FVector(0.0, 0.0, 20.0));
    LabelText->SetWorldSize(12.0f);
    LabelText->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    LabelText->SetGenerateOverlapEvents(false);

    Caption = FText::FromString(TEXT("Museum label"));
}

void AMuseumQueryLabel::OnConstruction(
    const FTransform& Transform)
{
    Super::OnConstruction(Transform);

    if (IsValid(LabelText))
    {
        LabelText->SetText(Caption);
    }
}

bool AMuseumQueryLabel::IsReadableNow() const
{
    return bReadable
        && !IsHidden()
        && !Caption.IsEmpty()
        && IsValid(QueryShape)
        && QueryShape->IsRegistered()
        && QueryShape->IsQueryCollisionEnabled();
}

USphereComponent* AMuseumQueryLabel::GetQueryShape() const
{
    return QueryShape.Get();
}

FText AMuseumQueryLabel::GetCaption() const
{
    return Caption;
}
```

Ở đây, `LabelText` không tham gia collision. `QueryShape` là đầu mối query duy nhất của nhãn. Tắt `Generate Overlap Events` vì bài **chủ động thực hiện scene query**, không dùng callback Begin/End Overlap. Không bật mô phỏng physics hoặc sự kiện va chạm chỉ để đọc mảng của một scene query.

`IsReadableNow()` là quy tắc riêng của ví dụ, không phải phép kiểm tra toàn bộ việc hiển thị: nó không xét mọi cơ chế culling, occlusion, khoảng cách vẽ hoặc quyền xem theo người dùng. Khi `Caption` đổi trong runtime, hàm đọc sẽ dùng giá trị mới; nếu cần dòng chữ trong thế giới đổi đồng thời, thêm setter cập nhật cả `Caption` lẫn `LabelText`. Việc đó không làm thay đổi bộ lọc trong bài.

### 4.4. `MuseumQueryPicker.h`

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MuseumQueryPicker.generated.h"

class AMuseumQueryLabel;
class UPrimitiveComponent;
class USceneComponent;

USTRUCT(BlueprintType)
struct FMuseumQueryReport
{
    GENERATED_BODY()

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    bool bEngineReportedOverlap = false;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 RawRows = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 RowRejected = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 RepeatedRows = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 UniqueProvisional = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 AmbiguousActors = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 AcceptedActors = 0;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    TMap<FString, int32> RejectedByReason;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    TArray<FString> AcceptedIds;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    FString Result = TEXT("NotRefreshed");
};

UCLASS()
class AMuseumQueryPicker : public AActor
{
    GENERATED_BODY()

public:
    AMuseumQueryPicker();

    UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Museum",
        meta = (ClampMin = "1.0", ClampMax = "1000.0"))
    float RadiusCm = 250.0f;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    FMuseumQueryReport LastReport;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    FString SelectedId;

    UPROPERTY(BlueprintReadOnly, Category = "Museum")
    int32 SelectedDistanceBucketCm = -1;

    UFUNCTION(BlueprintCallable, Category = "Museum")
    bool RefreshLabels();

    UFUNCTION(BlueprintCallable, Category = "Museum")
    bool TryReadSelection(FText& OutText, FString& OutReason);

private:
    UPROPERTY(VisibleAnywhere, Category = "Museum")
    TObjectPtr<USceneComponent> SceneRoot;

    TWeakObjectPtr<AMuseumQueryLabel> SelectedActor;
    TWeakObjectPtr<UPrimitiveComponent> SelectedShape;

    void ClearSelection();
};
```

### 4.5. `MuseumQueryPicker.cpp`

```cpp
#include "MuseumQueryPicker.h"

#include "MuseumQueryLabel.h"
#include "CollisionQueryParams.h"
#include "CollisionShape.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneComponent.h"
#include "Components/SphereComponent.h"
#include "Engine/OverlapResult.h"
#include "Engine/World.h"
#include "UObject/ObjectKey.h"

namespace MuseumLabelQuery
{
    struct FCandidate
    {
        TWeakObjectPtr<AMuseumQueryLabel> Actor;
        TWeakObjectPtr<UPrimitiveComponent> Shape;
        FString Id;
        int32 DistanceBucketCm = 0;
    };

    static bool IsValidId(const FString& Id)
    {
        if (Id.Len() < 1 || Id.Len() > 32)
        {
            return false;
        }

        for (int32 Index = 0; Index < Id.Len(); ++Index)
        {
            const TCHAR C = Id[Index];
            const bool bLower = C >= TEXT('a') && C <= TEXT('z');
            const bool bDigit = C >= TEXT('0') && C <= TEXT('9');
            const bool bDash = Index > 0 && C == TEXT('-');

            if (!(bLower || bDigit || bDash))
            {
                return false;
            }
        }

        return true;
    }

    static bool IsFiniteVector(const FVector& Value)
    {
        return FMath::IsFinite(Value.X)
            && FMath::IsFinite(Value.Y)
            && FMath::IsFinite(Value.Z);
    }
}

AMuseumQueryPicker::AMuseumQueryPicker()
{
    PrimaryActorTick.bCanEverTick = false;

    SceneRoot = CreateDefaultSubobject<USceneComponent>(
        TEXT("SceneRoot"));
    SetRootComponent(SceneRoot);
}

void AMuseumQueryPicker::ClearSelection()
{
    SelectedActor.Reset();
    SelectedShape.Reset();
    SelectedId.Reset();
    SelectedDistanceBucketCm = -1;
}

bool AMuseumQueryPicker::RefreshLabels()
{
    // Contract: call only on the game thread.
    check(IsInGameThread());

    ClearSelection();
    LastReport = FMuseumQueryReport();

    UWorld* World = GetWorld();
    if (!IsValid(World) || !World->IsGameWorld())
    {
        LastReport.Result = TEXT("BadContext");
        return false;
    }

    const FVector Origin = GetActorLocation();
    if (!MuseumLabelQuery::IsFiniteVector(Origin)
        || !FMath::IsFinite(RadiusCm)
        || RadiusCm < 1.0f
        || RadiusCm > 1000.0f)
    {
        LastReport.Result = TEXT("BadRequest");
        return false;
    }

    FCollisionObjectQueryParams ObjectTypes;
    ObjectTypes.AddObjectTypesToQuery(ECC_WorldDynamic);

    FCollisionQueryParams Params(
        SCENE_QUERY_STAT(MuseumLabelScan), false);
    Params.AddIgnoredActor(this);

    TArray<FOverlapResult> Raw;
    LastReport.bEngineReportedOverlap =
        World->OverlapMultiByObjectType(
            Raw,
            Origin,
            FQuat::Identity,
            ObjectTypes,
            FCollisionShape::MakeSphere(RadiusCm),
            Params);

    LastReport.RawRows = Raw.Num();

    auto Reject = [this](const TCHAR* Reason)
    {
        ++LastReport.RowRejected;
        ++LastReport.RejectedByReason.FindOrAdd(
            FString(Reason));
    };

    TSet<TObjectKey<AMuseumQueryLabel>> SeenActors;
    TArray<MuseumLabelQuery::FCandidate> Candidates;

    for (const FOverlapResult& Row : Raw)
    {
        AActor* Actor = Row.GetActor();
        UPrimitiveComponent* Component = Row.GetComponent();

        if (!IsValid(Actor) || !IsValid(Component))
        {
            Reject(TEXT("InvalidReference"));
            continue;
        }

        if (Actor->GetWorld() != World
            || Component->GetWorld() != World
            || Component->GetOwner() != Actor)
        {
            Reject(TEXT("WrongContext"));
            continue;
        }

        AMuseumQueryLabel* Label = Cast<AMuseumQueryLabel>(Actor);
        if (!IsValid(Label))
        {
            Reject(TEXT("NotMuseumLabel"));
            continue;
        }

        USphereComponent* ExpectedShape = Label->GetQueryShape();
        if (!IsValid(ExpectedShape) || Component != ExpectedShape)
        {
            Reject(TEXT("WrongComponent"));
            continue;
        }

        if (!Label->IsReadableNow())
        {
            Reject(TEXT("NotReadable"));
            continue;
        }

        const FString Id = Label->LabelId;
        if (!MuseumLabelQuery::IsValidId(Id))
        {
            Reject(TEXT("BadId"));
            continue;
        }

        const FVector Center = Component->GetComponentLocation();
        if (!MuseumLabelQuery::IsFiniteVector(Center))
        {
            Reject(TEXT("BadDistance"));
            continue;
        }

        const double DistanceCm = (Center - Origin).Size();
        if (!FMath::IsFinite(DistanceCm))
        {
            Reject(TEXT("BadDistance"));
            continue;
        }

        // An overlapping shape may have its center outside the radius.
        if (DistanceCm > static_cast<double>(RadiusCm))
        {
            Reject(TEXT("OutsideCenterRange"));
            continue;
        }

        const TObjectKey<AMuseumQueryLabel> ActorKey(Label);
        if (SeenActors.Contains(ActorKey))
        {
            ++LastReport.RepeatedRows;
            continue;
        }

        SeenActors.Add(ActorKey);

        MuseumLabelQuery::FCandidate Candidate;
        Candidate.Actor = Label;
        Candidate.Shape = Component;
        Candidate.Id = Id;
        Candidate.DistanceBucketCm =
            FMath::FloorToInt(DistanceCm);
        Candidates.Add(MoveTemp(Candidate));
    }

    LastReport.UniqueProvisional = Candidates.Num();

    TMap<FString, int32> IdCounts;
    for (const MuseumLabelQuery::FCandidate& Candidate : Candidates)
    {
        ++IdCounts.FindOrAdd(Candidate.Id);
    }

    Candidates.RemoveAll(
        [this, &IdCounts](
            const MuseumLabelQuery::FCandidate& Candidate)
        {
            const int32* Count = IdCounts.Find(Candidate.Id);
            const bool bAmbiguous = Count && *Count > 1;

            if (bAmbiguous)
            {
                ++LastReport.AmbiguousActors;
            }

            return bAmbiguous;
        });

    Candidates.Sort(
        [](const MuseumLabelQuery::FCandidate& Left,
           const MuseumLabelQuery::FCandidate& Right)
        {
            if (Left.DistanceBucketCm != Right.DistanceBucketCm)
            {
                return Left.DistanceBucketCm
                    < Right.DistanceBucketCm;
            }

            return Left.Id.Compare(
                Right.Id, ESearchCase::CaseSensitive) < 0;
        });

    LastReport.AcceptedActors = Candidates.Num();
    for (const MuseumLabelQuery::FCandidate& Candidate : Candidates)
    {
        LastReport.AcceptedIds.Add(Candidate.Id);
    }

    if (Candidates.IsEmpty())
    {
        LastReport.Result = Raw.IsEmpty()
            ? TEXT("NoRaw")
            : TEXT("NoAccepted");
        return false;
    }

    const MuseumLabelQuery::FCandidate& Best = Candidates[0];
    SelectedActor = Best.Actor;
    SelectedShape = Best.Shape;
    SelectedId = Best.Id;
    SelectedDistanceBucketCm = Best.DistanceBucketCm;
    LastReport.Result = TEXT("Ready");

    UE_LOG(LogTemp, Display,
        TEXT("MuseumQuery raw=%d rejected=%d repeated=%d ")
        TEXT("provisional=%d ambiguous=%d accepted=%d selected=%s"),
        LastReport.RawRows,
        LastReport.RowRejected,
        LastReport.RepeatedRows,
        LastReport.UniqueProvisional,
        LastReport.AmbiguousActors,
        LastReport.AcceptedActors,
        *SelectedId);

    return true;
}

bool AMuseumQueryPicker::TryReadSelection(
    FText& OutText,
    FString& OutReason)
{
    check(IsInGameThread());

    OutText = FText::GetEmpty();
    OutReason.Reset();

    const TWeakObjectPtr<AMuseumQueryLabel> PreviousActor =
        SelectedActor;
    const TWeakObjectPtr<UPrimitiveComponent> PreviousShape =
        SelectedShape;
    const FString PreviousId = SelectedId;

    // Do not trust the preview snapshot from an earlier input event.
    if (!RefreshLabels())
    {
        OutReason = LastReport.Result;
        return false;
    }

    const bool bSamePreview =
        PreviousActor.IsValid()
        && PreviousShape.IsValid()
        && PreviousActor.Get() == SelectedActor.Get()
        && PreviousShape.Get() == SelectedShape.Get()
        && PreviousId == SelectedId;

    if (!bSamePreview)
    {
        // Keep the NEW preview, but do not silently read a different label.
        OutReason = TEXT("SelectionChanged");
        return false;
    }

    AMuseumQueryLabel* Label = SelectedActor.Get();
    UPrimitiveComponent* Shape = SelectedShape.Get();

    if (!IsValid(Label)
        || !IsValid(Shape)
        || Label->GetWorld() != GetWorld()
        || Shape->GetWorld() != GetWorld()
        || Shape->GetOwner() != Label
        || Shape != Label->GetQueryShape()
        || !Label->IsReadableNow()
        || Label->LabelId != SelectedId)
    {
        ClearSelection();
        OutReason = TEXT("ExpiredSelection");
        return false;
    }

    OutText = Label->GetCaption();
    OutReason = TEXT("Read");
    return true;
}
```

### 4.6. Ranh giới tích hợp

- Hình giao vùng chưa chắc có tâm trong vùng; `OutsideCenterRange` thực hiện quy tắc theo tâm.
- Chỉ `QueryShape` chính xác được nhận, không thay bằng tag hoặc tên Component.
- `SeenActors` dùng `TObjectKey` làm khóa identity trong `TSet`; preview và ứng viên vẫn dùng weak pointer để không giữ Actor sống. Khóa identity chỉ phục vụ khử trùng, không thay thế việc resolve và kiểm tra hiệu lực trước lúc đọc. Cách tách hai vai trò này theo [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine) và [API TObjectKey](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/TObjectKey?application_version=5.5) của Epic.
- `LastReport` là ảnh chụp; không giữ raw pointer qua timer hoặc callback.
- ID mơ hồ chỉ được phát hiện trong tập ứng viên hiện tại, không phải toàn map. Muốn tính duy nhất toàn cục cần kiểm tra authoring riêng.
- “Read” chỉ trả `FText`; không gọi dịch vụ hoặc thay đổi gameplay trong vòng duyệt.
- Hàm chỉ dành cho game thread. `check` là tiền điều kiện phát triển, không phải bộ điều phối thread hoặc hàng rào an toàn cho Shipping.

### 4.7. Các mã kết quả của tính năng

| Mã | Ý nghĩa | Giao diện nên làm |
|---|---|---|
| `NotRefreshed` | Chưa có lần quét | Hiển thị hướng dẫn làm mới |
| `BadContext` | Không có game World phù hợp | Không chọn và báo không thể quét ở ngữ cảnh hiện tại |
| `BadRequest` | Bán kính hoặc tọa độ đầu vào không hợp lệ | Không chọn, sửa cấu hình |
| `NoRaw` | Truy vấn không trả raw row | Xóa preview và nội dung cũ |
| `NoAccepted` | Có raw rows nhưng không còn ứng viên | Xóa preview; xem các bộ đếm lý do loại |
| `Ready` | Có danh sách đã xếp hạng | Hiện `SelectedId` và ô khoảng cách |
| `SelectionChanged` | Lúc xác nhận, lựa chọn khác ảnh xem trước | Chỉ cập nhật preview, yêu cầu xác nhận lại |
| `ExpiredSelection` | Kiểm tra cuối không còn đáp ứng hợp đồng | Xóa nội dung, không đọc bằng tham chiếu cũ |
| `Read` | Đã trả nội dung của nhãn đã xác nhận | Hiển thị `OutText` |

`LastReport.Result` mô tả kết quả **refresh**. `OutReason` mô tả lần **xác nhận đọc**. Vì vậy sau `SelectionChanged`, report có thể là `Ready` cho preview mới trong khi lần đọc vừa rồi thất bại. Không gộp hai trường này thành một Boolean duy nhất.

### 4.8. Các bất biến có thể đối chiếu mà không đoán

Sau một refresh hợp lệ đã duyệt mảng, ba đẳng thức sau phải đúng:

```text
RawRows = RowRejected + RepeatedRows + UniqueProvisional
UniqueProvisional = AmbiguousActors + AcceptedActors
RowRejected = tổng các giá trị trong RejectedByReason
```

Ngoài ra:

- `AcceptedIds.Num() == AcceptedActors`.
- `AcceptedActors > 0` khi và chỉ khi `RefreshLabels()` trả `true`.
- Nếu `RefreshLabels()` trả `false` thì `SelectedId` rỗng và `SelectedDistanceBucketCm == -1`.
- Accepted IDs không trùng nhau và đã sắp theo cùng khóa dùng cho lựa chọn.
- `AmbiguousActors` đếm số Actor bị loại vì ID mơ hồ, không đếm số nhóm ID.
- `RepeatedRows` chỉ đếm raw row lặp lại sau khi hàng đó đã qua toàn bộ điều kiện.

Các lần `BadContext` hoặc `BadRequest` chưa chạy query; các bộ đếm giữ 0 sau khi report được đặt lại. Không dùng đẳng thức để suy ra đã có scene query trong hai trường hợp này.

## 5. Dựng cảnh và nối giao diện tối thiểu

### 5.1. Chuẩn bị một map thử riêng

1. Tạo dự án C++ hoặc dùng một map thử trong dự án có sẵn. Đưa bốn tệp vào cùng game module và biên dịch bằng quy trình của dự án.
2. Tạo một Actor `MuseumQueryPicker` ở `(0, 0, 120)`, đặt `RadiusCm = 250` và scale `(1, 1, 1)`.
3. Đặt các `MuseumQueryLabel` theo bảng dưới, giữ scale bằng 1. Tọa độ Unreal dùng trong bài được hiểu theo centimet.
4. Điền `Caption` khác nhau để nhận ra nội dung của từng nhãn. Giữ ID không có khoảng trắng.
5. Thêm một Actor trang trí riêng với sphere hoặc box collision loại `WorldDynamic`, `Query Only`. Không dùng lớp nhãn cho Actor trang trí.
6. Có thể tạo Blueprint con của lớp nhãn để thêm mesh phụ cho ca sai Component. Không thay root hoặc xóa `QueryShape` mặc định.

| Tên ghi trong sổ thử | Actor/class | Vị trí tâm | ID | Trạng thái |
|---|---|---|---|---|
| Nhãn A | `MuseumQueryLabel` | `(80.7, 0, 120)` | `art-a` | Cho phép đọc |
| Nhãn B | `MuseumQueryLabel` | `(80.2, 0, 120)` | `art-b` | Cho phép đọc |
| Nhãn C | `MuseumQueryLabel` | `(140, 0, 120)` | `art-c` | `bReadable = false` |
| Nhãn D | `MuseumQueryLabel` | `(260, 0, 120)` | `art-d` | Cho phép đọc, tâm ngoài vùng |
| Đồ trang trí | Actor khác lớp nhãn | `(40, 0, 120)` | Không dùng | `WorldDynamic`, có query collision |
| Mesh phụ A | Component thêm vào nhãn A | Gần tâm nhãn A | Không dùng | Có query collision để thử bị loại |

Nhãn D có thể giao vùng truy vấn nhờ bán kính shape 12 cm, dù tâm cách 260 cm. Nó vẫn phải bị `OutsideCenterRange` nếu có raw row. Không biến sự vắng mặt của hàng D trong một lần chạy thành bằng chứng rằng nhánh kiểm tra khoảng cách đã được thực thi.

Để thử nhãn ở đúng biên, dùng một ca riêng có tâm cách 250 cm, không thay đổi đồng thời nhiều yếu tố. Với quy tắc `DistanceCm > RadiusCm`, tâm trên biên được chấp nhận nếu được query trả về và các điều kiện khác đều đúng.

### 5.2. Nối Level Blueprint hoặc UI

Trong map thử chỉ đặt **một** Picker. Tạo tham chiếu rõ ràng tới instance đó trong Level Blueprint. Không dùng quy tắc “lấy Picker đầu tiên” trong một map có nhiều Picker rồi coi là đã chọn đúng ngữ cảnh.

Giao diện tối thiểu cần bốn ô:

- Preview: `SelectedId` và `SelectedDistanceBucketCm`.
- Refresh status: `LastReport.Result`.
- Read status: `OutReason` của lần xác nhận đọc.
- Nội dung: `OutText`, chỉ hiển thị khi lần đọc trả `true`.

Luồng Blueprint:

```text
BeginPlay
  -> gọi RefreshLabels trên Picker đã tham chiếu
  -> cập nhật Preview + Refresh status từ Picker
  -> xóa Nội dung

Sự kiện nút "Làm mới"
  -> gọi RefreshLabels
  -> cập nhật Preview + Refresh status
  -> xóa Read status và Nội dung của lần trước

Sự kiện nút "Đọc nhãn đang xem trước"
  -> gọi TryReadSelection
  -> luôn cập nhật lại Preview + Refresh status
  -> hiển thị OutReason
  -> nếu Return Value true: hiển thị OutText
  -> nếu Return Value false: xóa Nội dung
```

Trong Details của một Blueprint thử nghiệm, quan sát `LastReport` sau lời gọi. Có thể dùng `Break Museum Query Report` và `Print String` để xem từng bộ đếm. Không in cả mảng mỗi Tick; bài không cần Tick. Nếu thêm nút bàn phím, dùng hệ thống input đang có của dự án để phát đúng hai sự kiện trên, không đưa input mapping vào hàm query.

## 6. Đối chiếu tay: từ bảy raw rows đến hai nhãn

Phần này là **fixture dữ liệu để đọc thuật toán**, không phải bản ghi từ một phiên Unreal đã chạy. Các hàng lặp được viết chủ động để kiểm tra khử trùng; engine không được giả định luôn trả đúng bảy hàng hoặc đúng thứ tự này.

Với tâm khảo sát và các nhãn ở trên, xét tập đầu vào logic:

| Thứ tự raw | Actor / Component | Thông tin liên quan | Phân loại cuối |
|---:|---|---|---|
| 1 | Đồ trang trí / Collision | Có trong query nhưng không thuộc lớp nhãn | `NotMuseumLabel` |
| 2 | A / MeshPhu | Đúng Actor, không phải `QueryShape` | `WrongComponent` |
| 3 | B / QueryShape | ID `art-b`, khoảng cách 80,2 | Ứng viên tạm B, ô 80 |
| 4 | A / QueryShape | ID `art-a`, khoảng cách 80,7 | Ứng viên tạm A, ô 80 |
| 5 | A / QueryShape | Lặp cùng Actor hợp lệ | `RepeatedRows` tăng 1 |
| 6 | C / QueryShape | Không được đọc | `NotReadable` |
| 7 | D / QueryShape | Tâm cách 260, bán kính yêu cầu 250 | `OutsideCenterRange` |

Kết quả suy ra bằng cách lần theo mã:

```text
RawRows            = 7
RowRejected        = 4
RepeatedRows       = 1
UniqueProvisional  = 2
AmbiguousActors    = 0
AcceptedActors    = 2

RejectedByReason:
  NotMuseumLabel      = 1
  WrongComponent      = 1
  NotReadable         = 1
  OutsideCenterRange  = 1

AcceptedIds = ["art-a", "art-b"]
SelectedId = "art-a"
SelectedDistanceBucketCm = 80
RefreshLabels() = true
LastReport.Result = "Ready"
```

B ở gần hơn A 0,5 cm nhưng A vẫn thắng vì hai nhãn cùng ô 80 và `art-a` xếp trước `art-b`. Nếu sản phẩm yêu cầu gần nhất tuyệt đối, cần đổi khóa đầu sang khoảng cách chưa lượng tử hóa, rồi giữ một quy tắc phá hòa rõ ràng. Không sửa dữ liệu thử để che đi đánh đổi hiện tại.

### 6.1. Kiểm tra việc không phụ thuộc thứ tự

Đảo ngược bảy hàng ở bảng, sau đó lần lại thuật toán:

- Mesh phụ A bị loại dù nằm trước hay sau `QueryShape`.
- Hàng `QueryShape` đầu tiên của A tạo ứng viên; hàng hợp lệ kế tiếp của cùng A là repeated row.
- Bộ đếm giữ nguyên với fixture này.
- Hai ứng viên vẫn có khóa `(80, art-a)` và `(80, art-b)`.
- Danh sách đã sắp xếp và lựa chọn cuối không đổi.

Đây là chứng minh bằng tay cho fixture, không phải một kết quả tự động đã chạy. Khi hiện thực bộ kiểm thử, có thể sinh nhiều hoán vị của cùng đầu vào giá trị và so kết quả. Không cần làm vật lý trả các hàng theo một thứ tự cố định.

### 6.2. Phân biệt hàng trùng và ID mơ hồ

Thêm một Actor E riêng biệt, ID cũng là `art-a`, tâm ở `(60, 0, 120)`, đủ điều kiện khác. Tập tạm lúc này gồm A, B, E:

```text
UniqueProvisional = 3
nhóm art-a = [A, E]
AmbiguousActors = 2
AcceptedActors = 1
AcceptedIds = ["art-b"]
SelectedId = "art-b"
```

Không chọn E chỉ vì E gần hơn. ID trùng đang là lỗi dữ liệu; việc loại toàn bộ nhóm tránh để thứ tự raw rows hoặc vị trí vô tình che lỗi. E không phải repeated row của A vì chúng là hai Actor khác nhau.

Nếu chỉ còn A và E mà không có B hợp lệ, kết quả là `NoAccepted`. Hệ thống không đổi tên ID lúc chạy, không chọn “Actor đầu tiên mang art-a” và không tự giải quyết lỗi nội dung bằng một tên ngẫu nhiên.

### 6.3. Phân biệt không có dữ liệu và không có đối tượng phù hợp

| Tập raw | Tập accepted | Kết quả refresh | Điều quan trọng |
|---|---|---|---|
| Rỗng | Rỗng | `NoRaw` | Không giữ lựa chọn cũ |
| Chỉ đồ trang trí | Rỗng | `NoAccepted` | Query có kết quả, tính năng không có nhãn |
| Chỉ nhãn đang đóng | Rỗng | `NoAccepted` | Xem lý do `NotReadable` |
| Hai nhãn có cùng ID | Rỗng | `NoAccepted` | `AmbiguousActors = 2` |
| Đồ trang trí và nhãn A hợp lệ | A | `Ready` | Raw rows nhiều hơn accepted actors |
| Một nhãn A, nhiều hàng hợp lệ lặp | A | `Ready` | Không nhân số lần đọc theo số hàng |

Khi debug, đọc cả trạng thái và bộ đếm. Một Boolean `false` không đủ để phân biệt “query không tìm được gì” với “tìm được nhiều đối tượng nhưng đều không phù hợp”.

## 7. Kế hoạch kiểm chứng có thể tái lập

### 7.1. Các lớp kiểm chứng không thay thế nhau

1. **Đọc mã và fixture:** kiểm tra thứ tự guard, đẳng thức bộ đếm, khóa sắp xếp, dữ liệu bị xóa khi thất bại. Có thể thực hiện mà không mở Unreal.
2. **Biên dịch dự án:** kiểm tra UHT, include, reflection và tương thích API của phiên bản Engine/module cụ thể.
3. **Chạy map thử:** kiểm tra cấu hình collision thực sự, raw rows thu được và giao diện cập nhật.
4. **Kiểm tra thay đổi trạng thái:** thay đổi nhãn giữa preview và xác nhận, kiểm tra không đọc lựa chọn khác một cách ngầm định.

**Trạng thái của artifact trong bài:** đã trình bày mã nguồn và đối chiếu logic dự kiến; chưa có bằng chứng UHT, biên dịch, Automation Test, PIE hay bản đóng gói đã chạy thành công. Người triển khai cần thực hiện các bước sau và ghi kết quả thật, không chuyển cột “mong đợi” thành “đã đạt”.

### 7.2. Ma trận nghiệm thu

Mỗi ca nên bắt đầu từ một bản đồ hoặc trạng thái đã biết. Sau khi sửa ca trước, khôi phục fixture rồi mới làm ca tiếp theo.

| Ca | Chuẩn bị / thao tác | Kết quả mong đợi | Bằng chứng cần lưu |
|---|---|---|---|
| T01 | Chỉ A và B hợp lệ ở khoảng cách nêu trên | Preview `art-a`, thứ tự A rồi B | Report và vị trí tâm |
| T02 | Thêm Actor trang trí có query collision gần hơn | Trang trí không được chọn; có `NotMuseumLabel` nếu có raw row của nó | Raw count, reason count |
| T03 | Thêm mesh query phụ trên A | Mesh phụ bị `WrongComponent`; A vẫn có thể được chọn nhờ shape chuẩn | Component trả về và report |
| T04 | Bật/tắt `bReadable` của A rồi refresh | Tắt A thì B được chọn; bật lại thì A được chọn | Hai report riêng |
| T05 | Làm `Caption` của A rỗng | A bị `NotReadable` | Caption, reason count |
| T06 | Đặt A hidden in game | A không được đọc | Trạng thái hidden và preview |
| T07 | Dùng ID `Art A` cho A | A bị `BadId` nếu qua các guard trước | ID đầu vào và report |
| T08 | Thêm E khác Actor với ID `art-a` | A và E cùng bị loại vì mơ hồ, B còn lại | `AmbiguousActors = 2` |
| T09 | Để D có shape cắt vùng nhưng tâm ngoài 250 | D không được chọn; nếu có raw row thì bị `OutsideCenterRange` | Tâm, bán kính shape và lý do |
| T10 | Dời mọi label/decor ra xa vùng | `NoRaw`, ID rỗng, bucket -1 | Report và UI đã xóa |
| T11 | Chỉ để đồ trang trí trong vùng | `NoAccepted`, không có nội dung cũ | Report và UI |
| T12 | Preview A, sau đó tắt đọc A, bấm đọc | Không trả nội dung B ngay; `SelectionChanged` nếu B được chọn mới | OutReason, OutText rỗng, preview B |
| T13 | Preview A, xóa A trước lần xác nhận | Không dùng Actor cũ để đọc; refresh quyết định lại | OutReason và report mới |
| T14 | Preview A, bấm đọc khi trạng thái không đổi | `Read`, nội dung của A | SelectedId và OutText |
| T15 | Đặt bán kính 0 hoặc giá trị không hữu hạn qua mã thử hợp lệ | `BadRequest`, xóa lựa chọn, không chạy query | Đầu vào và report |
| T16 | Đổi QueryShape của A sang No Collision | A không được chọn ở lần refresh sau | Thiết lập collision và report |
| T17 | Dùng fixture giá trị có hàng A lặp, đổi thứ tự hàng | Kết quả khử trùng và xếp hạng không đổi | Bảng lần theo hoặc kiểm thử giá trị |
| T18 | Preview A, đổi ID của A thành ID hợp lệ khác rồi đọc | Không đọc ngầm bằng ID mới; `SelectionChanged` nếu còn ứng viên | Hai ID, OutReason và preview mới |

Không tạo con trỏ hỏng để thử `InvalidReference`. Nếu cần kiểm tra hiệu lực tham chiếu, dùng vòng đời UObject/Actor bình thường trong một map thử hoặc kiểm thử được kiểm soát; weak pointer và getter phải được resolve lại. Không truy cập vùng nhớ đã giải phóng để “xem IsValid có bắt được không”.

Một số guard như `WrongContext` là phòng vệ tích hợp và không nên cố tạo ra bằng việc ghép các con trỏ World không tương thích trong gameplay thật. Kiểm thử tích hợp có thể kiểm tra hợp đồng context mà không chế tạo dữ liệu bộ nhớ sai.

## 8. Lỗi thường gặp và cách sửa

| Cách làm sai | Biểu hiện | Nguyên nhân / hệ quả | Cách sửa cụ thể |
|---|---|---|---|
| Dùng phần tử đầu của raw array | Đổi bố trí cảnh hoặc số Component thì chọn khác | Thứ tự raw chưa phải thứ tự ưu tiên; đồ trang trí có thể đứng đầu | Lọc, khử trùng, loại ID mơ hồ rồi sort trước khi chọn |
| Chỉ Cast Actor | Mesh phụ của nhãn được coi là đầu mối hợp lệ | Cast chỉ xác nhận lớp Actor, không xác nhận Component đại diện | So con trỏ Component với đúng `QueryShape` của nhãn |
| Dedup trước khi lọc Component | Shape chuẩn A bị bỏ khi mesh phụ A đến trước | Mesh phụ đã làm Actor bị đánh dấu là đã gặp | Chỉ thêm khóa Actor vào `SeenActors` sau mọi guard của hàng |
| Dùng `bBlockingHit` làm quyền đọc | Đồ trang trí chặn trace cũng được chọn | Tính chất collision không biểu thị điều kiện nội dung | Tách trạng thái vật lý khỏi `IsReadableNow` và các guard nghiệp vụ |
| Cho rằng mọi mảng Multi đều đầy đủ phía sau blocker | Lọc mãi vẫn thiếu nhãn trong raw rows | API by channel có hợp đồng dừng; hậu lọc không sinh hàng còn thiếu | Đọc đúng API, xác định chính sách che khuất; không lén bỏ vật chắn rồi query tiếp |
| Đếm hàng thay vì Actor | Số nhãn tăng khi thêm mesh hoặc hàng lặp | Một Actor có thể góp nhiều raw rows, khiến thống kê sai đơn vị | Ghi riêng `RawRows`, `RepeatedRows`, `UniqueProvisional` và `AcceptedActors` |
| Tự sửa ID trùng khi query | ID và nội dung đổi khó tái hiện | Việc query đã âm thầm sửa dữ liệu authoring | Loại cả nhóm mơ hồ; sửa ID ở dữ liệu cảnh rồi thử lại |
| Sort bằng tên Outliner | Đổi tên hiển thị làm đổi lựa chọn | Tên phục vụ biên tập bị dùng nhầm làm khóa nghiệp vụ | Dùng `LabelId` hợp lệ; không chấp nhận dấu gạch ngang ở ký tự đầu |
| So khoảng cách bằng tolerance trong comparator | Ba khoảng cách gần nhau cho thứ tự khó giải thích | Quan hệ gần-bằng không bảo đảm tính bắc cầu cho sort | So ô số nguyên trước, ID duy nhất sau; ghi rõ đánh đổi độ phân giải 1 cm |
| Không reset output khi thất bại | Người xem vẫn thấy nội dung nhãn cũ | UI đang ghép report mới với nội dung từ lần đọc trước | Xóa selection đầu refresh, xóa `OutText` đầu lần đọc, UI xóa nội dung khi trả false |
| Bật Generate Overlap Events để “sửa” query rỗng | Có callback nhưng raw array vẫn không đúng | Callback overlap và scene query chủ động là hai cơ chế khác nhau | Kiểm tra loại query, Object Type và query collision của shape; giữ callback ngoài thuật toán |
| Tin preview qua nhiều frame | Nhãn đã đóng hoặc đổi ID vẫn được đọc | Ảnh xem trước không bảo đảm trạng thái lúc xác nhận | Query lại, so cùng Actor, Component, ID; khi khác chỉ cập nhật preview và yêu cầu xác nhận |
| Dùng ID như một reference sống | Actor mới có cùng ID bị coi là lựa chọn đã xác nhận | ID nội dung không chứng minh cùng identity hay hiệu lực UObject | Giữ weak identity của preview, resolve lại và kiểm tra hợp đồng trước khi lấy nội dung |

## 9. Bài thực hành độc lập

Làm trên một bản map thử riêng. Với mỗi bài, ghi đầu vào, expected output và kết quả quan sát hoặc ghi rõ chưa chạy.

### Bài 1 — Phân loại từng hàng

Cho năm raw rows: đồ trang trí, mesh phụ của nhãn P, shape chuẩn P hợp lệ, shape chuẩn P lặp và shape chuẩn Q bị tắt đọc. P có ID `print-p`, khoảng cách 120,3 cm, không có ID mơ hồ.

Hãy tính đủ sáu bộ đếm, danh sách accepted IDs và lựa chọn. Giải thích vì sao mesh phụ P không làm P bị mất khỏi tập ứng viên.

### Bài 2 — Xếp hạng và lượng tử hóa

Ba nhãn hợp lệ:

| Nhãn | ID | Khoảng cách |
|---|---|---:|
| X | `panel-z` | 99,9 cm |
| Y | `panel-a` | 100,0 cm |
| Z | `panel-b` | 100,7 cm |

Xác định thứ tự. Sau đó đổi khoảng cách X thành 100,2 cm và tính lại. Không dùng thứ tự của bảng để phá hòa.

### Bài 3 — ID mơ hồ không phải hàng lặp

Có ba Actor M, N, O cùng đủ điều kiện. M và N đều có ID `map-a`; O có ID `map-b`. M xuất hiện ba raw rows hợp lệ, N và O mỗi Actor một hàng. Tính repeated rows, unique provisional, ambiguous actors và accepted actors. Điều gì xảy ra nếu O bị tắt đọc?

### Bài 4 — Thiết kế một chính sách khác có thể kiểm tra

Bảo tàng muốn ưu tiên nhãn thuộc ngôn ngữ hiện tại `vi`, sau đó mới xét khoảng cách. Ba Actor khác nhau đã qua mọi guard khác, ID duy nhất và tâm đều trong vùng:

| ID | Ngôn ngữ | Khoảng cách |
|---|---|---:|
| `guide-a` | `vi` | 180,4 cm |
| `guide-0` | `en` | 20,1 cm |
| `guide-c` | `vi` | 180,9 cm |

Chọn chính sách ưu tiên có fallback, rồi mô tả:

- Trường dữ liệu cần bổ sung.
- Quy tắc khi không có nhãn đúng ngôn ngữ.
- Khóa xếp hạng mới.
- Thứ tự và lựa chọn cho ba ca độc lập: (a) bảng ban đầu; (b) chỉ còn `guide-0`; (c) khôi phục bảng ban đầu, riêng `guide-0` đổi sang `vi` và cách 180,2 cm.
- Tối thiểu ba ca nghiệm thu cho tie và fallback, ghi rõ dấu hiệu UI khi dùng ngôn ngữ dự phòng.

Không thay đổi collision để mã hóa ngôn ngữ. Phân biệt rõ “lọc bỏ ngôn ngữ khác” với “ưu tiên rồi có thể fallback”.

### Bài 5 — Preview thay đổi

Preview ban đầu là A với ID `art-a`. Trước lúc đọc, A bị đóng và B có ID `art-b` trở thành lựa chọn mới; B có nội dung không rỗng và giữ nguyên Actor, Component, ID qua hai lần bấm. Viết luồng UI cho lần bấm đọc thứ nhất và thứ hai. Nêu vì sao tự gọi `TryReadSelection` lần nữa ngay trong nhánh thất bại có thể trái ý nghĩa xác nhận của tính năng.

## 10. Câu hỏi tự kiểm tra

1. Tại sao một hàng có Actor đúng lớp vẫn có thể bị `WrongComponent`?
2. `IsValid` khác gì `IsReadableNow`?
3. Vì sao không được dùng khoảng cách giữa điểm khảo sát và Actor origin thay cho tâm shape mà không sửa hợp đồng?
4. Một mảng raw không rỗng có buộc `RefreshLabels` trả `true` không?
5. Hai Actor có cùng ID khác gì hai raw rows của cùng Actor?
6. Bỏ một hàng decor của multi line trace by channel có bảo đảm đã xét các nhãn phía sau không?
7. `LastReport.Result = Ready` và `OutReason = SelectionChanged` có mâu thuẫn không?
8. Bài đã chứng minh điều gì về determinism, và chưa chứng minh điều gì?

## 11. Đáp án ẩn và gợi ý đối chiếu

<details>
<summary>Đáp án bài 1 — Hàng thô và Actor duy nhất</summary>

`RawRows = 5`, `RowRejected = 3`, `RepeatedRows = 1`, `UniqueProvisional = 1`, `AmbiguousActors = 0`, `AcceptedActors = 1`. Ba lý do loại là `NotMuseumLabel`, `WrongComponent`, `NotReadable`, mỗi lý do một hàng.

Danh sách accepted là `["print-p"]`, lựa chọn P, ô khoảng cách 120. Mesh phụ bị loại trước khi P được thêm vào `SeenActors`, nên shape chuẩn P xuất hiện sau vẫn tạo ứng viên. Kiểm tra `5 = 3 + 1 + 1` và `1 = 0 + 1`.

</details>

<details>
<summary>Đáp án bài 2 — Thứ tự theo khóa, không theo cảm giác</summary>

Ban đầu: X có khóa `(99, panel-z)`, Y là `(100, panel-a)` và Z là `(100, panel-b)`. Thứ tự X, Y, Z.

Sau khi đổi X thành 100,2: cả ba cùng ô 100. Thứ tự theo ID là Y, Z, X. X không đứng trước Z chỉ vì 100,2 nhỏ hơn 100,7; khóa đầu chỉ giữ ô centimet. Nếu không chấp nhận đánh đổi này, phải đổi hợp đồng xếp hạng.

</details>

<details>
<summary>Đáp án bài 3 — Loại trùng và loại mơ hồ</summary>

Có 5 raw rows. M tạo một ứng viên và hai repeated rows; N, O mỗi Actor tạo một ứng viên. Vì vậy `RepeatedRows = 2`, `UniqueProvisional = 3`, `AmbiguousActors = 2`, `AcceptedActors = 1`. Chỉ O còn lại với ID `map-b`.

Nếu O tắt đọc, hàng của O bị `NotReadable`. Tập tạm chỉ còn M và N; cả hai bị loại vì ID `map-a` mơ hồ. Khi ấy `UniqueProvisional = 2`, `AmbiguousActors = 2`, `AcceptedActors = 0` và kết quả `NoAccepted`.

</details>

<details>
<summary>Gợi ý bài 4 — Một chính sách ưu tiên có fallback</summary>

Một lời giải hợp lệ: thêm `LanguageCode` ở nhãn, truyền ngôn ngữ hiện tại vào yêu cầu. Giữ các nhãn ngôn ngữ khác trong tập nếu fallback được cho phép. Khóa là `(LanguagePenalty, DistanceBucketCm, LabelId)`, trong đó penalty bằng 0 nếu đúng ngôn ngữ, bằng 1 nếu khác.

Khi không có nhãn đúng ngôn ngữ, chọn nhãn ngôn ngữ khác theo hai khóa sau và UI ghi rõ fallback. Với dữ kiện đề bài:

- Ca (a): `guide-a`, `guide-c`, rồi `guide-0`; chọn `guide-a`. Hai nhãn `vi` có penalty 0, cùng ô 180, nên ID phá hòa; nhãn `en` gần hơn nhưng penalty 1.
- Ca (b): chỉ còn `guide-0`, chọn nó và hiển thị dấu hiệu ngôn ngữ dự phòng vì không còn ứng viên `vi`.
- Ca (c): cả ba có penalty 0 và ô 180; thứ tự `guide-0`, `guide-a`, `guide-c`, nên chọn `guide-0` theo ID, không phải do khoảng cách lẻ nhỏ hơn.

Ba ca tương ứng nghiệm thu ưu tiên ngôn ngữ, fallback và tie. Nếu chính sách khác là không fallback, ngôn ngữ phải trở thành guard loại thay vì penalty; đó không phải chính sách đã chọn cho lời giải này.

</details>

<details>
<summary>Đáp án bài 5 — Không xác nhận thay người xem</summary>

Lần thứ nhất: refresh chọn B, hàm nhận ra không còn cùng preview A nên trả `false`, `OutReason = SelectionChanged`, `OutText` rỗng. UI hiển thị preview B và yêu cầu xác nhận lại.

Lần thứ hai: nếu B vẫn được chọn với cùng Component và ID, hàm trả `Read` cùng nội dung B. Tự gọi lần hai ngay trong nhánh thất bại làm mất bước người xem chấp nhận preview mới, vì vậy không phù hợp hợp đồng.

</details>

<details>
<summary>Đáp án câu hỏi tự kiểm tra</summary>

1. Actor có thể chứa mesh phụ hoặc nhiều collision Component; chỉ shape đại diện chính xác được chấp nhận.
2. `IsValid` liên quan hiệu lực UObject tại thời điểm kiểm tra; `IsReadableNow` là điều kiện nội dung và Component riêng của bài. Cần cả hai tầng.
3. Actor origin và tâm shape có thể khác nhau. Thay điểm đo có thể thay kết quả ở biên và đổi thứ tự.
4. Không. Tất cả raw rows có thể là đồ trang trí, sai Component, không được đọc hoặc ID mơ hồ.
5. Hai hàng cùng Actor là vấn đề khử trùng theo identity; hai Actor cùng ID là sự mơ hồ dữ liệu trong tập ứng viên.
6. Không. Hậu lọc không bổ sung kết quả mà query đã không trả về do hợp đồng dừng ở blocker.
7. Không. Report là trạng thái lần refresh mới; lý do đọc cho biết lần xác nhận không còn khớp preview cũ.
8. Khóa xếp hạng cho cùng tập dữ liệu và các ô khoảng cách tạo lựa chọn không phụ thuộc hoán vị raw rows. Bài không chứng minh vật lý hay số thực giống nhau giữa mọi frame, máy và nền tảng.

</details>

## 12. Checklist nghiệm thu

- [ ] Đối chiếu từng guard World, hiệu lực UObject và owner Component; không dereference trước kiểm tra.
- [ ] Thử mesh phụ đứng trước shape chuẩn; mesh phụ bị loại nhưng nhãn vẫn tạo ứng viên.
- [ ] Kiểm tra ID dài 1–32 ký tự, đúng tập ASCII và không bắt đầu bằng dấu gạch ngang.
- [ ] Đối chiếu khoảng cách theo tâm shape, đơn vị cm và quy tắc nhận tâm đúng biên bán kính.
- [ ] Lần theo fixture bảy hàng và đối chiếu đủ ba đẳng thức bộ đếm ở mục 4.8.
- [ ] Thêm Actor khác cùng ID; cả nhóm bị loại trước sort, không tự đổi tên hoặc chọn tùy ý.
- [ ] Đảo thứ tự raw rows của cùng fixture; accepted IDs và lựa chọn cuối không đổi.
- [ ] Chạy riêng ca `NoRaw` và `NoAccepted`; kiểm tra ID rỗng, bucket -1 và UI không giữ nội dung cũ.
- [ ] Đổi preview giữa hai thao tác; lần bấm đầu chỉ cập nhật preview mới, không đọc ngầm nhãn thay thế.
- [ ] Ghi phiên bản Engine, kết quả biên dịch và kết quả map thử thật, hoặc ghi rõ chưa chạy; không dùng bảng dự kiến làm chứng cứ.
- [ ] Giữ phạm vi overlap nhãn bảo tàng đồng bộ; nếu mở rộng đường nhìn, mạng hoặc bất đồng bộ, ghi hợp đồng và tiêu chí thử riêng trước khi tích hợp.

## 13. Tài liệu tham khảo

- [UWorld::OverlapMultiByObjectType](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/UWorld/OverlapMultiByObjectType?application_version=5.5): kiểm tra chữ ký, kiểu mảng đầu ra và ý nghĩa Boolean của đúng hàm dùng trong artifact.
- [FOverlapResult::GetActor](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FOverlapResult/GetActor?application_version=5.5): đối chiếu cách lấy Actor liên quan đến Component của overlap.
- [FHitResult](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/Engine/Engine/FHitResult?application_version=5.5): tra cứu trường dữ liệu khi chuyển sang trace hoặc sweep; không gán ngữ nghĩa hit cho overlap.
- [Using a Multi Line Trace by Channel](https://dev.epicgames.com/documentation/unreal-engine/using-a-multi-line-trace-raycast-by-channel-in-unreal-engine): đối chiếu giới hạn của multi trace theo channel, đặc biệt ý nghĩa blocking hit đầu tiên.
- [Object Pointers](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine): đối chiếu tham chiếu sở hữu, weak reference, giới hạn vòng đời UObject và khuyến nghị khóa identity trong container.
- [TObjectKey](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/UObject/TObjectKey?application_version=5.5): tra kiểu khóa identity, header `UObject/ObjectKey.h` và constructor từ con trỏ UObject dùng cho `SeenActors`.

Các trang API có thể hiện phiên bản khác phiên bản dự án. Dùng bộ chọn phiên bản của tài liệu và header Engine tương ứng để kiểm tra trước khi tích hợp. Nguồn chính thức giải thích cơ chế Engine; quy tắc nhãn, ID, ô khoảng cách và từ chối preview thay đổi trong bài là thiết kế của sản phẩm mẫu.
