# Sử dụng UPROPERTY và TObjectPtr để phản ánh tham chiếu UObject

> **Trọng tâm:** Một địa chỉ C++ còn nằm trong biến không có nghĩa là Unreal Engine biết bạn đang giữ đối tượng. Với tham chiếu lâu dài trong một UObject đang còn được hệ thống giữ sống, hãy khai báo property phù hợp và dùng `TObjectPtr<T>`. Đồng thời, luôn thiết kế rõ lúc tham chiếu có thể rỗng và lúc phải bỏ nó.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt macro phản ánh `UPROPERTY` với kiểu con trỏ `TObjectPtr`.
2. Vẽ đường tham chiếu từ Actor đang hoạt động đến UObject dữ liệu qua member và container được phản ánh.
3. Viết một nhóm lớp C++ tạo dữ liệu trưng bày bằng `NewObject`, giữ, đọc và bỏ tham chiếu mà không tự giải phóng UObject.
4. Nhận ra giới hạn của raw pointer cục bộ, member không phản ánh và cache yếu.
5. Thiết kế kiểm tra không đọc con trỏ treo, không giả định chu kỳ garbage collection và không nhầm tham chiếu với replication.

## 1. Bối cảnh và phạm vi

Bài thực hành nhắm **Unreal Engine 5.6**, một project C++ desktop, chạy logic trên game thread. Bối cảnh là phòng triển lãm ảo: Actor điều phối giữ các thẻ dữ liệu về hiện vật. Không cần mesh, tài sản tải ngoài, multiplayer hay plugin bổ sung.

Mã dưới đây là fixture học tập được soạn để người học tích hợp và kiểm tra. **Chưa biên dịch, chưa chạy Unreal Editor, chưa chạy PIE hay đóng gói trong quá trình biên soạn.** Những bảng kết quả là tiêu chí và dự đoán để đối chiếu, không phải log thực nghiệm.

## 2. Hai câu hỏi khác nhau: kiểu dữ liệu và khả năng được phản ánh

### 2.1. UPROPERTY nói điều gì?

Một biến thành viên có thể hoàn toàn hợp lệ trong C++ nhưng không có trong mô tả property của Unreal. `UPROPERTY(...)` là dấu đánh để Unreal Header Tool sinh thông tin cho hệ thống property; các specifier quyết định thêm cách editor, Blueprint và serialization nhìn thấy trường đó. Nó không phải cú pháp đặt trước một biến cục bộ.

Ví dụ thiết kế cho dữ liệu tạm của Actor:

```cpp
UPROPERTY(Transient)
TObjectPtr<UExhibitCard> CurrentCard = nullptr;

UPROPERTY(Transient)
TArray<TObjectPtr<UExhibitCard>> Catalog;
```

`Transient` ở đây thể hiện ý định không lưu những giá trị runtime này theo cơ chế serialization thông thường. Nó **không** có nghĩa “garbage collector bỏ qua property”. `VisibleInstanceOnly` nếu được thêm vào chỉ điều khiển việc quan sát trên Details, không phải điều kiện để tạo một tham chiếu mạnh. Xem [Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6).

### 2.2. TObjectPtr nói điều gì?

`TObjectPtr<T>` là kiểu con trỏ dành cho lớp dẫn xuất từ `UObject`; đây là cách khai báo phù hợp cho nhiều member UObject trong UE5. Với property được phản ánh, nó tham gia theo dõi tham chiếu mạnh. Chỉ đổi `UExhibitCard*` thành `TObjectPtr<UExhibitCard>` ở một trường không phản ánh không tự tạo ra đường giữ sống.

Raw pointer vẫn phù hợp làm tham số hoặc biến mượn ngắn hạn. Cache quan sát qua nhiều thời điểm nên cân nhắc `TWeakObjectPtr`, vì cache ấy có thể không muốn giữ dữ liệu sống. `TObjectPtr` không phải con trỏ asset theo đường dẫn và không tự tải một asset chưa được nạp. Xem bảng lựa chọn tại [Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6).

### 2.3. Bảng phân biệt trong tình huống triển lãm

| Khai báo | Vai trò trong fixture | Điều không được suy ra |
| --- | --- | --- |
| `UPROPERTY() TObjectPtr<UExhibitCard> CurrentCard;` | Thẻ hiện đang chọn | Giá trị luôn khác null |
| `UPROPERTY() TArray<TObjectPtr<UExhibitCard>> Catalog;` | Danh mục cần giữ | Chỉ cần tên kiểu `TArray` ở bất kỳ đâu cũng đủ |
| `UExhibitCard* BorrowedCard;` không có property | Địa chỉ mượn được xóa trước khi kết thúc thao tác minh họa | Unreal sẽ tự cập nhật biến này |
| `TArray<UExhibitCard*> BorrowedCards;` không có property | Bộ địa chỉ mượn trong cùng thao tác | Container native này giữ các phần tử sống |
| `UExhibitCard* Local = CurrentCard.Get();` | Đọc nhanh khi nguồn mạnh còn hợp lệ | Có thể cất `Local` qua timer hoặc callback bất kỳ |
| `TWeakObjectPtr<UExhibitCard> LastObservedCard;` | Quan sát thẻ gần nhất | Cache quan sát là một chủ giữ mạnh |

Hai dòng đầu phải nằm trong đối tượng được hệ thống tham chiếu tới. Nếu toàn bộ đối tượng chứa không còn reachable, chỉ riêng các member của nó không biến cả nhóm thành root.

## 3. Tư duy theo đồ thị thay vì theo địa chỉ

Trong fixture, Actor được đặt vào level đang chơi. Hãy lập luận theo đường giữ tham chiếu:

```text
World/Level đang hoạt động
        |
        v
AExhibitReferenceLab
        |-- CurrentCard (property) ----------> thẻ A
        |
        |-- Catalog (property)
                 |-- phần tử 0 -------------> thẻ A
                 |-- phần tử 1 -------------> thẻ B

LastObservedCard ---- quan sát yếu ----------> thẻ A
```

Một thẻ có thể được giữ bởi nhiều property. Bỏ `CurrentCard` chưa bỏ phần tử tương ứng trong `Catalog`; ngược lại, xóa danh mục chưa bỏ thẻ đang chọn. Khi muốn kết thúc phiên triển lãm, thiết kế phải xử lý cả hai đường.

Garbage collector lần theo đồ thị tham chiếu từ tập root; một nhóm đối tượng không còn đường đi từ root không được giữ chỉ vì chúng trỏ vòng sang nhau. Với Actor/Component, việc kết thúc gameplay hoặc yêu cầu hủy có quy tắc vòng đời riêng, không thể dùng một property mạnh như lời bảo đảm Actor vẫn sử dụng được. Xem [Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6).

**Không thay thế đồ thị bằng Outer.** `NewObject<UExhibitCard>(this)` đặt Actor làm Outer cho dữ liệu; trong thiết kế này, các property mới là những đường giữ dữ liệu được chủ động khai báo. Không giả định một UObject cha giữ sống mọi đối tượng được tạo với nó làm Outer.

Luồng xử lý dự kiến:

```mermaid
flowchart TD
    A[Actor bắt đầu phiên] --> B[Tạo thẻ bằng NewObject]
    B --> C[Đưa ngay vào Catalog được phản ánh]
    C --> D[Khởi tạo dữ liệu thẻ]
    D --> E[Chọn CurrentCard]
    E --> F[Ghi cache quan sát yếu]
    F --> G[Đọc qua nguồn đã kiểm tra]
    G --> H{Người dùng bỏ tham chiếu nào?}
    H -->|Bỏ lựa chọn| I[CurrentCard thành null]
    H -->|Xóa danh mục| J[Catalog rỗng]
    H -->|Kết thúc phiên| K[Bỏ cả hai nguồn mạnh]
    I --> L[Kiểm tra các nguồn còn lại]
    J --> L
    K --> M[Không tiếp tục dùng địa chỉ mượn cũ]
    L --> N[In snapshot an toàn]
    M --> N
```

## 4. Hợp đồng vòng đời trước khi viết mã

Fixture dùng các quy ước sau:

- `CurrentCard` được phép rỗng: phòng chưa mở, người dùng bỏ lựa chọn hoặc phiên đã kết thúc.
- `Catalog` là nguồn giữ những thẻ đang thuộc phiên. Số phần tử là kích thước danh mục, không phải số UObject còn sống trong toàn engine.
- `LastObservedCard` chỉ phục vụ quan sát. Không dùng nó để yêu cầu thẻ tiếp tục tồn tại.
- Các địa chỉ raw không phản ánh chỉ được điền, sử dụng và xóa trong một hàm đồng bộ; trong khoảng đó thẻ còn được giữ bởi property.
- Mã không gọi `delete`, không gọi thủ công `BeginDestroy`, không đánh dấu rác để ép một kết quả.
- `ClearAllReferences` có nghĩa bỏ những nguồn giữ do Actor này quản lý, không có nghĩa đối tượng đã được giải phóng ngay lập tức.
- Mọi hàm của fixture được gọi trên game thread. Không chuyển con trỏ sang tác vụ nền, timer hay lambda trì hoãn trong bài này.

Đối với UObject thông thường, hãy dùng factory của engine để tạo. Constructor chỉ thiết lập mặc định; logic khởi tạo theo phiên được đặt tại thời điểm runtime phù hợp. Xem [Objects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6) và [UObject Instance Creation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6).

## 5. Sản phẩm mẫu: phòng triển lãm có danh mục và thẻ hiện tại

### 5.1. Chuẩn bị tích hợp

Ví dụ giả định module game có tên **ExhibitLab**, vì vậy macro export là `EXHIBITLAB_API`. Nếu module thực tế khác tên, thay macro bằng macro module do Unreal tạo, không tạo một macro rỗng để che lỗi.

Tạo các lớp trong module game hiện có:

```text
Source/ExhibitLab/
  ExhibitCard.h
  ExhibitReferenceLab.h
  ExhibitReferenceLab.cpp
```

Giữ các tệp module và target mà template project đã tạo. Trong `ExhibitLab.Build.cs`, module cần các dependency chuẩn:

```csharp
PublicDependencyModuleNames.AddRange(
    new string[] { "Core", "CoreUObject", "Engine" }
);
```

Đây là dòng cấu hình cần đối chiếu trong module hiện có, không phải toàn bộ nội dung Build.cs. Không thêm lần thứ hai nếu dependency đã có.

### 5.2. ExhibitCard.h

Thẻ là dữ liệu UObject thuần, không có transform, không phải Actor. Không cần một tệp .cpp riêng vì hai hàm nhỏ được định nghĩa ngay trong lớp.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "UObject/Object.h"
#include "ExhibitCard.generated.h"

UCLASS(BlueprintType)
class EXHIBITLAB_API UExhibitCard : public UObject
{
    GENERATED_BODY()

public:
    void Initialize(FName InId, const FText& InLabel)
    {
        ExhibitId = InId;
        Label = InLabel;
    }

    FText GetLabel() const
    {
        return Label;
    }

private:
    UPROPERTY(Transient)
    FName ExhibitId = NAME_None;

    UPROPERTY(Transient)
    FText Label;
};
```

`ExhibitCard.generated.h` là include cuối. Không tự tạo nội dung generated header: UHT sinh nó khi project được xây dựng theo pipeline Unreal.

### 5.3. ExhibitReferenceLab.h

Header biết tên `UExhibitCard` qua forward declaration. File .cpp sẽ include định nghĩa đầy đủ trước khi tạo thẻ và gọi phương thức của thẻ.

```cpp
#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "UObject/ObjectPtr.h"
#include "UObject/WeakObjectPtrTemplates.h"
#include "ExhibitReferenceLab.generated.h"

class UExhibitCard;

UCLASS()
class EXHIBITLAB_API AExhibitReferenceLab : public AActor
{
    GENERATED_BODY()

public:
    AExhibitReferenceLab();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|References")
    void CreateExhibits();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|References")
    void ClearCurrent();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|References")
    void ClearCatalog();

    UFUNCTION(BlueprintCallable, Category = "Exhibit|References")
    void ClearAllReferences();

    UFUNCTION(BlueprintPure, Category = "Exhibit|References")
    FText GetCurrentLabel() const;

    UFUNCTION(BlueprintCallable, Category = "Exhibit|References")
    void PrintSnapshot() const;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(
        const EEndPlayReason::Type EndPlayReason) override;

private:
    void InspectBorrowedExamples();

    UPROPERTY(Transient, VisibleInstanceOnly, Category = "Exhibit")
    TObjectPtr<UExhibitCard> CurrentCard = nullptr;

    UPROPERTY(Transient, VisibleInstanceOnly, Category = "Exhibit")
    TArray<TObjectPtr<UExhibitCard>> Catalog;

    // Weak observer: intentionally does not keep the target alive.
    TWeakObjectPtr<UExhibitCard> LastObservedCard;

    // Comparison only. Filled and cleared inside one synchronous call.
    // Never used as persistent lifetime ownership.
    UExhibitCard* BorrowedCard = nullptr;
    TArray<UExhibitCard*> BorrowedCards;
};
```

Hai trường `Borrowed...` không phải khuyến nghị lưu cache raw. Chúng tồn tại để nhìn rõ sự khác nhau giữa một member native và một property. Mã cố ý không để chúng giữ địa chỉ sau khi hàm minh họa trả về.

### 5.4. ExhibitReferenceLab.cpp

```cpp
#include "ExhibitReferenceLab.h"

#include "ExhibitCard.h"
#include "UObject/UObjectGlobals.h"

AExhibitReferenceLab::AExhibitReferenceLab()
{
    PrimaryActorTick.bCanEverTick = false;
}

void AExhibitReferenceLab::BeginPlay()
{
    Super::BeginPlay();
    CreateExhibits();
    PrintSnapshot();
}

void AExhibitReferenceLab::CreateExhibits()
{
    ClearAllReferences();

    UExhibitCard* First = NewObject<UExhibitCard>(this);
    Catalog.Add(First);
    First->Initialize(
        FName(TEXT("ceramic-vase")),
        FText::FromString(TEXT("Ceramic vase")));

    UExhibitCard* Second = NewObject<UExhibitCard>(this);
    Catalog.Add(Second);
    Second->Initialize(
        FName(TEXT("woven-basket")),
        FText::FromString(TEXT("Woven basket")));

    CurrentCard = Catalog[0];
    LastObservedCard = CurrentCard.Get();

    InspectBorrowedExamples();
}

void AExhibitReferenceLab::InspectBorrowedExamples()
{
    // This is a short synchronous borrow from a reflected strong field.
    UExhibitCard* Local = CurrentCard.Get();
    if (!IsValid(Local))
    {
        return;
    }

    BorrowedCard = Local;
    BorrowedCards.Add(Local);

    // CurrentCard and Catalog still retain this object here.
    // No delayed callback, forced GC, or ownership release in this function.
    UE_LOG(
        LogTemp,
        Display,
        TEXT("Borrowed label=%s; borrowed array count=%d"),
        *BorrowedCard->GetLabel().ToString(),
        BorrowedCards.Num());

    // Clear untracked addresses before returning.
    BorrowedCards.Reset();
    BorrowedCard = nullptr;
}

void AExhibitReferenceLab::ClearCurrent()
{
    CurrentCard = nullptr;
}

void AExhibitReferenceLab::ClearCatalog()
{
    Catalog.Reset();
}

void AExhibitReferenceLab::ClearAllReferences()
{
    // Defensive cleanup of the comparison fields.
    BorrowedCards.Reset();
    BorrowedCard = nullptr;

    CurrentCard = nullptr;
    Catalog.Reset();

    // Keep only the weak observer for later inspection.
}

FText AExhibitReferenceLab::GetCurrentLabel() const
{
    UExhibitCard* Local = CurrentCard.Get();
    if (!IsValid(Local))
    {
        return FText::FromString(TEXT("(no current card)"));
    }

    return Local->GetLabel();
}

void AExhibitReferenceLab::PrintSnapshot() const
{
    UE_LOG(
        LogTemp,
        Display,
        TEXT("Current=%s; Catalog=%d; ObservedValid=%s"),
        *GetCurrentLabel().ToString(),
        Catalog.Num(),
        LastObservedCard.IsValid() ? TEXT("true") : TEXT("false"));
}

void AExhibitReferenceLab::EndPlay(
    const EEndPlayReason::Type EndPlayReason)
{
    ClearAllReferences();
    LastObservedCard.Reset();
    Super::EndPlay(EndPlayReason);
}
```

### 5.5. Đọc quyết định thiết kế trong mã

- **Tạo rồi ghi nhận ngay:** kết quả `NewObject` được đưa vào `Catalog` trước khi thực hiện các thao tác tùy biến với dữ liệu.
- **Tách danh mục và lựa chọn:** giao diện có thể không chọn thẻ nào mà danh mục vẫn tồn tại.
- **Dùng nguồn có hợp đồng:** `Local` trong getter được lấy từ property của chính Actor trong lời gọi đồng bộ, không lấy từ một địa chỉ cũ không rõ nguồn.
- **Kết quả rỗng có nghĩa rõ:** getter trả nhãn dự phòng, thay vì ép người gọi luôn cung cấp một thẻ.
- **Quan sát không giữ:** snapshot dùng weak observer để kiểm tra, không cố đọc một raw pointer sau khi bỏ các nguồn mạnh.
- **Không tích lũy tick:** fixture chỉ phản ứng khi tạo, bỏ hoặc in trạng thái, không cần cập nhật mỗi frame.
- **Kết thúc gameplay chủ động:** EndPlay bỏ dữ liệu phiên, không chờ một giả định rằng “Actor đã rời màn nên mọi dữ liệu lập tức biến mất”.

`IsValid` không phải bộ kiểm tra địa chỉ tùy ý. Không lấy một raw pointer có thể đã treo, đưa vào `IsValid` rồi coi đó là thiết kế an toàn. Hàm kiểm tra trạng thái UObject chỉ hữu ích khi chính nguồn tham chiếu có hợp đồng vòng đời đúng. API mô tả phép kiểm tra đối tượng tại [IsValid, Epic API](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/IsValid?lang=en-US).

### 5.6. Phân tích thiết kế và nhánh biên cần giữ

Sản phẩm của ca gồm đủ ba tệp ở trên, cấu hình dependency của module hiện có, một instance Actor trong level và bản đối chiếu các ca A–F ở mục 6. Không cần tạo mesh hoặc asset để chứng minh quan hệ tham chiếu. Hai đầu vào cố định là thẻ `ceramic-vase` với nhãn `Ceramic vase` và thẻ `woven-basket` với nhãn `Woven basket`; sau tạo, danh mục có hai phần tử và lựa chọn là thẻ đầu.

| Quyết định thiết kế | Vì sao chọn | Đánh đổi phải nhận biết |
| --- | --- | --- |
| Giữ danh mục và lựa chọn bằng hai property riêng | Bỏ lựa chọn không có nghĩa đóng phòng; danh mục vẫn giữ các thẻ để chọn lại | Khi kết thúc phiên phải dọn cả hai, không đoán theo trạng thái UI |
| Chọn `Transient` cùng `VisibleInstanceOnly` | Người thực hành xem tham chiếu của instance trong Details mà không sửa trực tiếp trường; giá trị runtime không được chủ định ghi theo serialization thông thường | Đây không phải cấu hình SaveGame hay quyền Blueprint ghi property; muốn mở quyền đó phải xem lại API |
| Getter trả `FText` theo giá trị và có nhãn dự phòng | Caller đọc kết quả trình bày, không cần cất một địa chỉ tới thẻ cũ; nhánh rỗng có đầu ra xác định | Nhãn đã lấy không tự cập nhật khi lựa chọn đổi, nên UI phải yêu cầu lại theo vòng đời của mình |
| Observer yếu tách khỏi nguồn mạnh | Quan sát không làm thay đổi chủ đích giữ của `CurrentCard` và `Catalog` | Observer hợp lệ sau dọn không đủ chứng minh có leak, cũng không xác nhận phiên còn mở |
| Dọn trong `EndPlay`, không đợi GC làm tín hiệu nghiệp vụ | Thời điểm rời gameplay được xử lý chủ động, không cần phụ thuộc lúc engine thu hồi bộ nhớ | Ca chưa triển khai event đóng phòng cho UI; muốn có event phải định nghĩa hợp đồng ngoài fixture |

**Nhánh biên có kết quả xác định:** Sau `ClearCurrent`, `GetCurrentLabel` trả `(no current card)` qua nhánh không hợp lệ của getter, nhưng danh mục vẫn có hai phần tử. Đây là tình huống API chấp nhận, không phải lỗi cấp phát và không được chữa bằng cách truy cập `Catalog[0]` để lén khôi phục lựa chọn. Sau `ClearAllReferences`, gọi lại lệnh dọn vẫn an toàn theo các thao tác reset hiện có; getter tiếp tục trả nhãn dự phòng.

**Giới hạn của nhánh lỗi:** Mẫu tạo một lớp UObject cụ thể bằng factory trên game thread, không nhận class tùy ý hoặc dữ liệu bất đồng bộ. Nó không triển khai phục hồi lỗi bộ nhớ, không có cơ chế giao dịch cho hai lần tạo thẻ và không báo đã thử lỗi cấp phát. Nếu tích hợp thất bại ở UHT hoặc build, dừng trước các ca PIE, lưu lỗi đầu tiên và kiểm tra tên header, macro module, include cùng dependency. Không thêm `try/catch`, `delete` hoặc cưỡng bức GC chỉ để tạo một biểu hiện lỗi có vẻ đã được xử lý.

Khi mở rộng sang callback trì hoãn, không được sao chép `Local` hay một trường `Borrowed...` vào callback rồi viện dẫn rằng getter đã kiểm tra trước đó. Điều kiện bảo đảm của lời gọi đồng bộ kết thúc khi hàm trả về. Muốn thay đổi mô hình đó phải thiết kế cách lấy lại tham chiếu và kiểm tra tại lần sử dụng mới; bài hiện tại cố ý giữ phạm vi đồng bộ để ba đường giữ có thể được đối chiếu độc lập.

## 6. Tích hợp và kiểm tra từng đường giữ

### 6.1. Các bước thực hiện của người học

1. Dùng project C++ UE 5.6 thử nghiệm hoặc nhánh riêng. Thay macro module nếu cần và đặt ba tệp đúng module.
2. Đóng editor khi thay đổi cấu trúc reflected class nếu workflow của project yêu cầu, rồi build bằng target Editor phù hợp. Không dùng việc autocomplete nhận tên lớp làm bằng chứng build thành công.
3. Mở một level nhỏ; đặt một instance `ExhibitReferenceLab` vào level.
4. Tạo Blueprint con nếu muốn gọi các hàm bằng sự kiện phím trong Level Blueprint. Dùng tham chiếu đến đúng instance đã đặt.
5. Chạy PIE. BeginPlay tạo hai thẻ và ghi snapshot đầu tiên vào Output Log.
6. Gọi lần lượt những ca độc lập ở bảng dưới. Mỗi ca bắt đầu lại bằng `CreateExhibits`.
7. Ghi engine version, bước gọi, snapshot thực tế và khác biệt. Không ghi “đạt” chỉ vì không có crash.
8. Kết thúc PIE, đối chiếu EndPlay và đảm bảo không có thao tác trì hoãn nào dùng địa chỉ mượn.

### 6.2. Ma trận kết quả dự kiến

| Ca độc lập | Chuỗi gọi sau CreateExhibits | Current dự kiến | Catalog dự kiến | Điều cần giải thích |
| --- | --- | --- | --- | --- |
| A | `PrintSnapshot` | Ceramic vase | 2 | Cả lựa chọn và danh mục cùng giữ thẻ đầu |
| B | `ClearCurrent`, `PrintSnapshot` | (no current card) | 2 | Danh mục vẫn giữ hai thẻ |
| C | `ClearCatalog`, `PrintSnapshot` | Ceramic vase | 0 | Lựa chọn vẫn giữ thẻ đầu |
| D | `ClearAllReferences`, `PrintSnapshot` | (no current card) | 0 | Actor này không còn nguồn mạnh của fixture |
| E | `ClearAllReferences` hai lần, `PrintSnapshot` | (no current card) | 0 | Lệnh dọn có thể gọi lặp mà không đọc dữ liệu cũ |
| F | `ClearAllReferences`, `CreateExhibits`, `PrintSnapshot` | Ceramic vase | 2 | Phiên mới tạo và ghi lại observer mới |

Trong A, B và C, observer của thẻ đầu được kỳ vọng hợp lệ khi Actor còn hoạt động và không có tác nhân ngoài can thiệp. Với D, **không đặt tiêu chí “ObservedValid phải false ngay”**: không còn nguồn giữ của fixture không đồng nghĩa đã thu gom xong; còn có thể tồn tại nguồn tham chiếu khác trong môi trường kiểm tra.

Nếu muốn nghiên cứu việc thu gom trong một phiên riêng, hãy giữ observer yếu và quan sát nó về sau, thay vì lưu raw pointer để thử gọi phương thức sau GC. Không cần ép GC cho tiêu chí bài này; không ấn định số frame, số giây hoặc số lượt thu gom để kết luận đối tượng chắc chắn đã bị giải phóng.

### 6.3. Tiêu chí nghiệm thu artifact

- Project nhận lớp và build thành công trong môi trường người học, với phiên bản và cấu hình được ghi lại.
- Ba đường tham chiếu `CurrentCard`, `Catalog`, observer được giải thích riêng.
- Ca B và C cho kết quả khác nhau đúng theo hợp đồng.
- Getter xử lý Current rỗng mà không dereference nó.
- Hai trường mượn không giữ địa chỉ khi hàm minh họa kết thúc.
- Ca D không đưa ra khẳng định thu gom tức thì.
- Không có `delete` UObject, kiểm tra raw pointer treo hay yêu cầu replication ngầm.
- Nếu chưa chạy được môi trường, kết quả được ghi **CHƯA CHẠY**, không ghi PASS giả định.

### 6.4. Hồ sơ chứng cứ và cổng nghiệm thu

Chuẩn bị một hồ sơ cho đúng project thử nghiệm: ghi phiên bản engine đầy đủ, target/configuration, tên module sau khi đổi macro, level và Actor instance được gọi. Bảng dưới ghi trạng thái của bài khi biên soạn, không phải log đã quan sát. Mỗi ca A–F bắt đầu bằng `CreateExhibits` mới; không cộng dồn B rồi C và đem so với dự đoán của C.

| Cổng | Chứng cứ cần thu trong môi trường thực | Trạng thái hiện có |
| --- | --- | --- |
| UHT/build | Ba tệp được module nhận, generated header được sinh và log build không có lỗi liên quan | CHƯA CHẠY |
| Đường giữ độc lập | Snapshot của B có Current rỗng/Catalog 2, của C có Current `Ceramic vase`/Catalog 0 | CHƯA CHẠY |
| Nhánh rỗng và dọn lặp | Snapshot D/E có nhãn dự phòng và Catalog 0; getter không đọc qua địa chỉ cũ | CHƯA CHẠY |
| Tạo lại và kết thúc | F có hai thẻ mới/lựa chọn đầu, observer được gán lại; EndPlay dọn các trường do Actor quản lý | CHƯA CHẠY |

Với mỗi hàng, giữ bước gọi, log hoặc lỗi thực tế và điều đã đối chiếu. Nếu build lỗi, các cổng cần runtime vẫn là CHƯA CHẠY, không được đánh “đạt” từ việc đọc code. Khi đọc snapshot, `Catalog=0` chỉ nói về container này; `ObservedValid=true` chỉ là quan sát của weak pointer ở lần in ấy. Không dùng hai con số đó thay cho phép đo số UObject toàn engine hoặc bằng chứng thu hồi tức thì.

## 7. Nullable, mất hiệu lực và reset đúng ý định

### 7.1. Khác null chưa phải hợp lệ cho gameplay

Tham chiếu có thể rỗng do chưa gán, do code reset hoặc do quy tắc cập nhật tham chiếu của engine. Đối với Actor/Component, yêu cầu hủy và thời điểm thu hồi bộ nhớ không phải một mốc duy nhất. Vì vậy, không chờ một địa chỉ thành null mới thừa nhận đối tượng đã kết thúc vai trò gameplay.

Bài này chọn một chính sách đơn giản: getter đọc từ nguồn được theo dõi, kiểm tra bằng `IsValid`, trả giá trị dự phòng khi không dùng được. Mã không khẳng định property sẽ trở thành null ở đúng frame gọi Destroy hoặc tại một chu kỳ GC cụ thể. Những khác biệt về vòng đời cần được xử lý theo loại đối tượng và cấu hình thực tế của project.

### 7.2. Reset là bỏ cạnh, không phải ra lệnh thu hồi

```cpp
CurrentCard = nullptr; // Bỏ một cạnh tham chiếu của Actor.
Catalog.Reset();       // Bỏ các cạnh do danh mục này giữ.
```

Nếu một hệ thống khác vẫn giữ thẻ A, dọn Actor hiện tại không có quyền kết luận thẻ A đã chết. Nếu không ai khác giữ, engine vẫn quyết định quá trình thu gom, không phải toán tử gán null.

Ngược lại, giữ dữ liệu mãi trong danh mục “để tránh crash” có thể làm phiên cũ không được giải phóng theo ý định. Cách sửa là rõ quyền giữ và thời điểm kết thúc, không phải giữ mạnh mọi thứ.

### 7.3. Các cơ chế không được đồng nhất

| Cơ chế | Câu hỏi nó trả lời trong thiết kế |
| --- | --- |
| Reflection | Engine có mô tả trường này không? |
| Tham chiếu mạnh | Đường dữ liệu nào góp phần giữ UObject? |
| Blueprint exposure | Blueprint được đọc hoặc gọi phần nào? |
| Serialization | Giá trị nào được ghi/đọc theo cơ chế lưu trữ tương ứng? |
| Replication | Dữ liệu nào được đồng bộ với cấu hình networking phù hợp? |

Fixture không thiết lập replication. Thêm `UPROPERTY` hay đổi kiểu sang `TObjectPtr` không tự biến một UObject runtime thành dữ liệu đồng bộ hoàn chỉnh trên client. Tương tự, lựa chọn `Transient` không tự triển khai một hệ thống save game.

## 8. Lỗi thường gặp và cách sửa

| Dấu hiệu | Nguyên nhân có khả năng | Hệ quả | Cách sửa |
| --- | --- | --- | --- |
| Member dùng TObjectPtr nhưng không có property | Chỉ thay kiểu, chưa khai báo đường reflection | Lập luận giữ dữ liệu không đúng | Đặt member phù hợp trong UCLASS và khai báo UPROPERTY |
| Danh mục native chứa raw pointer tồn tại nhiều frame | Nghĩ tên TArray tự bảo đảm GC | Địa chỉ trong cache có thể lỗi thời | Dùng property container mạnh hoặc weak cache theo mục đích |
| Bỏ Current mà dữ liệu vẫn còn | Catalog còn tham chiếu | Kết luận sai rằng GC bị lỗi | Vẽ mọi nguồn giữ trước khi dọn |
| Xóa Catalog nhưng giao diện vẫn đọc được thẻ đầu | Current vẫn giữ thẻ đầu | Dọn phiên không đầy đủ | Bỏ cả lựa chọn nếu phiên thật sự kết thúc |
| Sau dọn dùng lại Local cũ | Biến mượn thoát khỏi phạm vi hợp đồng | Có thể đọc bộ nhớ không còn hợp lệ | Không cất raw pointer; lấy lại từ nguồn hợp lệ hoặc observer yếu |
| UHT phàn nàn generated header | Include không đúng tên hoặc không ở cuối nhóm include | Không sinh được metadata | Kiểm tra tên lớp, tên tệp và vị trí generated include |
| NewObject hoặc lời gọi hàm của thẻ không nhận kiểu | Chỉ forward declare nhưng thiếu định nghĩa ở .cpp | Lỗi biên dịch kiểu chưa đầy đủ | Include ExhibitCard.h tại .cpp |
| Dữ liệu “mất” sau khi hủy Actor | Đồng nhất tham chiếu mạnh với quyền cấm hủy gameplay | Dùng đối tượng sai vòng đời | Dọn/đổi trạng thái và kiểm tra hợp lệ tại nơi sử dụng |
| UObject được tạo bằng new hoặc giải phóng bằng delete | Áp dụng ownership C++ thường vào UObject | Phá cơ chế quản lý của engine | Dùng NewObject cho ca runtime và bỏ nguồn giữ khi kết thúc |
| Snapshot D khác dự đoán false ngay | Giả định lịch GC cố định | Test không ổn định | Chỉ kiểm tra nguồn mạnh đã bỏ; quan sát yếu không ép thời điểm |
| Có UPROPERTY nhưng Blueprint không sửa được | Chưa khai báo quyền Blueprint, hoặc property chỉ để C++ | Nhầm lỗi GC với lỗi exposure | Chọn specifier đúng theo API mong muốn |
| Chờ con trỏ tự rỗng để báo đóng phòng | Dùng chi tiết bộ nhớ thay cho trạng thái nghiệp vụ | UI đóng muộn hoặc sai | Có sự kiện/trạng thái kết thúc phiên riêng khi cần |

Đừng chữa mọi tình huống bằng `AddToRoot`. Rooting thủ công làm thay đổi trách nhiệm dọn dẹp và che khuất bài toán tham chiếu đang học. Với lớp C++ không dẫn xuất UObject cần giữ UObject lâu dài, hãy nghiên cứu cơ chế hỗ trợ phù hợp thay vì lén cất raw pointer; đó là thiết kế khác ngoài fixture này.

## 9. Bài thực hành độc lập

Các bài dưới đây độc lập với mã phòng triển lãm. Không cần thay đổi fixture để trả lời.

### Bài 1. Bộ thẻ chuyến tham quan

Một UObject điều phối chuyến tham quan còn reachable có:

- `UPROPERTY() TObjectPtr<UObject> Selected;`
- `UPROPERTY() TArray<TObjectPtr<UObject>> Stops;`

Selected và phần tử đầu của Stops cùng tham chiếu thẻ P. Không có nguồn giữ nào khác được biết. Khi gán Selected thành null, có thể kết luận P không còn được bộ điều phối giữ không? Hãy đề xuất thao tác cần có nếu thực sự muốn bỏ mọi đường của bộ điều phối đến P.

### Bài 2. Cache native của cửa sổ công cụ

Một lớp C++ thường, không phải UObject, cất `TArray<UObject*> CachedItems;` và đọc lại vào ngày làm việc tiếp theo. Mục đích của cache chỉ là quan sát, không kéo dài đời sống dữ liệu. Chọn một kiểu phần tử phù hợp hơn, nêu cách truy cập và giải thích vì sao thêm chữ “TObjectPtr” chưa giải quyết đủ vấn đề.

### Bài 3. Phân loại ba yêu cầu

Một nhóm phát triển đưa ra ba yêu cầu:

1. Thẻ dữ liệu runtime không ghi vào level khi lưu.
2. Designer được xem tham chiếu của instance trong Details nhưng không sửa trực tiếp.
3. Client nhận đầy đủ trạng thái thẻ của server.

Yêu cầu nào có thể thể hiện ý định ban đầu bằng specifier đã học, yêu cầu nào cần một thiết kế hệ thống ngoài phạm vi việc gắn UPROPERTY? Không cần triển khai networking.

### Bài 4. Tìm test nguy hiểm

Một test lưu raw pointer Q, bỏ mọi property mạnh rồi ép thu gom. Sau đó test gọi `IsValid(Q)` và, nếu true, in tên của Q. Hãy chỉ ra vấn đề ở chính thiết kế test và viết kế hoạch kiểm tra thay thế không dereference địa chỉ có thể treo.

### Bài 5. Header tách rời

Trong `GalleryHolder.h`, một Actor có property `TObjectPtr<UGalleryCard>`, nhưng header chỉ biết tên lớp qua forward declaration. File `GalleryHolder.cpp` gọi `NewObject<UGalleryCard>(this)` và `Card->Initialize`. Nêu những include và ràng buộc cấu trúc header cần kiểm tra trước khi đổ lỗi cho GC.

## 10. Câu hỏi tự kiểm tra

1. UPROPERTY và TObjectPtr có phải hai cách viết tương đương không?
2. Vì sao property mạnh nằm trong một đối tượng không còn reachable chưa đủ để giữ cả nhóm sống?
3. Bỏ tham chiếu có luôn đồng nghĩa giải phóng bộ nhớ tại chỗ không?
4. Một raw pointer cục bộ có tự động sai trong mọi trường hợp không?
5. Kiểu TArray có tự đăng ký mọi container vào đồ thị GC không?
6. Vì sao IsValid không thay thế hợp đồng vòng đời của một raw pointer tùy ý?
7. Vì sao fixture cần xử lý Current rỗng dù Current dùng TObjectPtr?
8. Có thể dùng sự tồn tại của UPROPERTY làm bằng chứng UObject đã được replicate không?

## 11. Đáp án và lời giải đối chiếu

<details>
<summary>Đáp án bài 1: bỏ một cạnh chưa đủ</summary>

Không. Stops vẫn có phần tử giữ P. Nếu chỉ muốn bỏ P mà giữ các điểm dừng khác, cần tìm và loại mọi phần tử tham chiếu P, đồng thời bỏ Selected nếu nó là P. Nếu kết thúc toàn bộ chuyến tham quan, có thể reset danh mục và lựa chọn.

Đó là bỏ các nguồn của bộ điều phối, không phải chứng minh P đã được thu gom. Phải xem có đối tượng khác giữ P không và không đặt lịch thu gom giả định.

</details>

<details>
<summary>Đáp án bài 2: cache yếu và cách đọc</summary>

Với mục đích quan sát, có thể dùng `TArray<TWeakObjectPtr<UObject>>` trong lớp native. Mỗi lần truy cập cần lấy lại một đối tượng còn hợp lệ từ phần tử yếu; nếu không còn, bỏ qua hoặc loại entry theo chính sách cache.

Ví dụ trong lời gọi đồng bộ trên game thread:

```cpp
for (const TWeakObjectPtr<UObject>& Entry : CachedItems)
{
    if (UObject* Item = Entry.Get())
    {
        // Use Item only within the intended synchronous operation.
    }
}
```

Đoạn này giả định đã đổi kiểu khai báo của CachedItems. Một `TObjectPtr` native đơn lẻ không tự làm container của lớp thường thành property được UHT phản ánh. Nếu yêu cầu thật sự là giữ mạnh, cần chọn cơ chế giữ của lớp native theo một thiết kế khác, không giả vờ cache quan sát đang sở hữu dữ liệu.

</details>

<details>
<summary>Đáp án bài 3: ba trục cấu hình</summary>

Yêu cầu 1 phù hợp với ý định của `Transient` trên trường runtime. Yêu cầu 2 phù hợp với `VisibleInstanceOnly` cho việc hiển thị instance; điều đó khác quyền truy cập của Blueprint.

Yêu cầu 3 cần thiết kế replication cho chủ thể mạng và tham chiếu/subobject liên quan. Chỉ có UPROPERTY, Transient hoặc TObjectPtr không đủ để kết luận client nhận đầy đủ dữ liệu. Không gắn một specifier bất kỳ rồi ghi nhận đã hoàn thành networking.

</details>

<details>
<summary>Đáp án bài 4: thay địa chỉ raw bằng quan sát có hợp đồng</summary>

Q có thể đã là địa chỉ treo khi test kiểm tra nó. IsValid không biến một địa chỉ bộ nhớ tùy ý thành một UObject an toàn để truy vấn.

Kế hoạch thay thế: tạo đối tượng trong môi trường kiểm soát; giữ nó qua property đã xác định; tạo weak observer khi đối tượng còn hợp lệ; bỏ các nguồn mạnh của bài test; chỉ truy vấn observer về sau. Không gọi phương thức qua Q. Tách hai kết luận: các nguồn mạnh đã được bỏ và đối tượng có còn được observer nhìn thấy hay không. Không quy định rằng nó phải biến mất ngay sau một thao tác cụ thể.

</details>

<details>
<summary>Đáp án bài 5: hoàn thiện cấu trúc C++ trước</summary>

Header cần include lớp cơ sở Actor và kiểu ObjectPtr phù hợp, cùng generated header đúng tên ở vị trí include cuối; forward declaration `class UGalleryCard;` phục vụ khai báo con trỏ.

.cpp cần include header của chính lớp, định nghĩa đầy đủ `GalleryCard.h` và khai báo factory NewObject từ header phù hợp như `UObject/UObjectGlobals.h`. Kiểm tra macro module, tên UCLASS, GENERATED_BODY và dependency Core/CoreUObject/Engine. Lỗi kiểu chưa đầy đủ hoặc UHT chưa chạy không phải bằng chứng đối tượng bị garbage collection.

</details>

<details>
<summary>Đáp án tự kiểm tra 1 đến 4</summary>

1. Không. UPROPERTY cung cấp khai báo phản ánh; TObjectPtr là kiểu trường. Thiết kế member giữ mạnh trong bài phối hợp cả hai.
2. Vì cần một đường tham chiếu từ hệ thống root đến nhóm, không chỉ các cạnh nội bộ.
3. Không. Reset bỏ đường giữ của bên thực hiện; thu hồi còn phụ thuộc đồ thị và quá trình engine quản lý.
4. Không. Có thể mượn ngắn hạn từ một nguồn hợp lệ trong thao tác đồng bộ; sai ở chỗ kéo dài thời gian dùng mà không còn hợp đồng bảo đảm.

</details>

<details>
<summary>Đáp án tự kiểm tra 5 đến 8</summary>

5. Không. Phải xem container được lưu ở đâu và được phản ánh/theo dõi bằng cơ chế nào.
6. Vì một địa chỉ treo không phải đầu vào mà code có thể tùy ý dò thử để chứng minh an toàn.
7. Nó có thể chưa gán, được reset hoặc mất tính sử dụng do vòng đời đối tượng. Nullable là một phần của API.
8. Không. Reflection và replication có liên hệ nhưng không đồng nhất; fixture không triển khai networking.

</details>

## 12. Checklist nghiệm thu tham chiếu của phiên

- [ ] Chỉ ra hai khai báo property mạnh và phân biệt chúng với các trường `Borrowed...` native trong header.
- [ ] Vẽ được đường từ Actor đang hoạt động tới từng thẻ; không dùng riêng quan hệ Outer làm bằng chứng giữ.
- [ ] Đối chiếu ca B/C độc lập để xác nhận bỏ một nguồn không bỏ nguồn còn lại.
- [ ] Gọi getter sau khi bỏ Current và xác nhận nhãn dự phòng, không tự khôi phục lựa chọn từ Catalog.
- [ ] Kiểm tra `BorrowedCard` và `BorrowedCards` được xóa trước khi hàm minh họa trả về, không capture chúng để dùng muộn.
- [ ] Rà `ClearAllReferences` và `EndPlay` để xác nhận các trường do Actor quản lý được dọn đúng vai trò.
- [ ] Không đặt điều kiện weak phải mất hiệu lực ngay trong ca D/E hoặc ép GC để làm điều kiện đó đúng.
- [ ] Không đưa raw pointer đã mất nguồn bảo đảm vào `IsValid` như phép dò địa chỉ.
- [ ] Kiểm tra generated include, định nghĩa đầy đủ trong .cpp, macro module và dependency trước khi quy lỗi cho GC.
- [ ] Ghi engine/configuration và kết quả thực theo từng cổng; giữ CHƯA CHẠY cho các ca chưa có bằng chứng.
- [ ] Tách rõ cấu hình Details/serialization của property khỏi yêu cầu Blueprint ghi dữ liệu, SaveGame hoặc replication.

## 13. Tài liệu tham khảo chính thức

1. [Epic: Object Pointers, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/object-pointers-in-unreal-engine?application_version=5.6). Đối chiếu lựa chọn strong, weak, raw và soft reference.
2. [Epic: Unreal Object Handling, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-object-handling-in-unreal-engine?application_version=5.6). Đối chiếu reflection, đồ thị tham chiếu và các lưu ý vòng đời.
3. [Epic: Properties, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/unreal-engine-uproperties?application_version=5.6). Tra specifier thay vì suy luận theo tên.
4. [Epic: Objects, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/objects-in-unreal-engine?application_version=5.6). Đối chiếu cấu trúc UCLASS, generated include và tạo UObject.
5. [Epic: UObject Instance Creation, UE 5.6](https://dev.epicgames.com/documentation/en-us/unreal-engine/creating-objects-in-unreal-engine?application_version=5.6). Đối chiếu vai trò NewObject và tham số Outer.
6. [Epic API: IsValid](https://dev.epicgames.com/documentation/unreal-engine/API/Runtime/CoreUObject/IsValid?lang=en-US). Trang API hiện hành cho phép kiểm tra tính sử dụng của UObject; trang này không được dùng làm bằng chứng đã build fixture trên UE 5.6.

Các trang hướng dẫn có liên kết chọn UE 5.6; trang API hiện hành có thể hiển thị phiên bản mới hơn. Khi tích hợp vào một nhánh engine khác, kiểm tra lại header/API của nhánh đó và ghi rõ phiên bản thử nghiệm.
